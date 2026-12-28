use anyhow::{Context, Result};
use midly::{live::LiveEvent, MidiMessage};
use rusty_link::{AblLink, SessionState};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};
use tracing::{debug, info, trace, warn};

/// Tags de eventos MIDI que se loguean a nivel INFO con tope de 1 linea por
/// segundo y tag. VU y MTC llegan a decenas de Hz: sin este tope llenarian
/// /tmp (tmpfs = RAM) en sesiones de horas. Los comandos manuales del puerto
/// de control (`force`) saltan el tope para que el usuario siempre vea lo que
/// mando.
const INFO_EVENT_TAGS: [&str; 10] = [
    "note", "cc", "beat", "vu", "mtc", "sysex", "poly", "pitch", "press", "program",
];

#[derive(Clone)]
pub struct LinkAdapter {
    pub link: Arc<Mutex<AblLink>>,
    pub state: Arc<Mutex<SessionState>>,
    pub follow: bool,
    last_beat_stamp: Arc<Mutex<u64>>,
    base_interval: Arc<Mutex<f64>>,
    last_bpm: Arc<Mutex<f64>>,
    last_logged_bpm: Arc<Mutex<f64>>,
    pending_hi: Arc<Mutex<u8>>,
    beat_count: Arc<Mutex<u64>>,
    /// Instante del ultimo log INFO de cada tag de `INFO_EVENT_TAGS`.
    info_gate: Arc<Mutex<[Option<Instant>; 10]>>,
}

impl LinkAdapter {
    /// Creates a new adapter that automatically connects to Ableton Link.
    pub fn new() -> Self {
        let link = AblLink::new(120.0);
        let state = SessionState::new();

        info!("Enabling Link");
        link.enable(true);

        // Start/stop sync: el transporte (play/stop de Mixxx) viaja por la
        // sesion Link hacia PC2 y cualquier otro peer (Ableton, etc).
        link.enable_start_stop_sync(true);
        link.set_start_stop_callback(|playing| {
            debug!(playing, "Link transport updated");
        });

        link.set_num_peers_callback(move |peers| {
            info!(peers, "Link updated");
        });

        Self { 
            link: Arc::new(Mutex::new(link)),
            state: Arc::new(Mutex::new(state)),
            follow: false,
            last_beat_stamp: Arc::new(Mutex::new(0)),
            base_interval: Arc::new(Mutex::new(0.0)),
            last_bpm: Arc::new(Mutex::new(0.0)),
            last_logged_bpm: Arc::new(Mutex::new(0.0)),
            pending_hi: Arc::new(Mutex::new(0)),
            beat_count: Arc::new(Mutex::new(0)),
            info_gate: Arc::new(Mutex::new([None; 10])),
        }
    }

    /// True si toca loguear este tag a nivel INFO (max 1 linea/segundo/tag).
    ///
    /// `force` (comandos manuales del puerto de control) sale del tope: lo que
    /// manda el usuario tiene que verse siempre en el log.
    fn allow_info(&self, tag: &str, force: bool) -> bool {
        let Some(i) = INFO_EVENT_TAGS.iter().position(|t| *t == tag) else {
            return true; // tag sin tope
        };
        if force {
            return true;
        }
        let Ok(mut gate) = self.info_gate.lock() else {
            return true;
        };
        let now = Instant::now();
        match gate[i] {
            Some(prev) if now.duration_since(prev) < Duration::from_secs(1) => false,
            _ => {
                gate[i] = Some(now);
                true
            }
        }
    }

    /// Handles an incoming MIDI event in raw form.
    ///
    /// (`&self`: el adaptador se comparte entre el callback de entrada, el
    /// hilo de control UDP y el generador de reloj; todo su estado vive
    /// detras de `Arc<Mutex<..>>`.)
    pub fn handle_raw_event(&self, stamp: u64, raw: &[u8], force: bool) -> Result<()> {
        // SysEx: tag por funcion para poder filtrar el log (`logs show a mtc`).
        // MTC fullframe: F0 7F 7F 01 01 hh mn ss fr F7.
        if raw.first() == Some(&0xF0) {
            let mtc = raw.len() >= 10
                && raw[1] == 0x7F
                && raw[2] == 0x7F
                && raw[3] == 0x01
                && raw[4] == 0x01;
            let tag = if mtc { "mtc" } else { "sysex" };
            if self.allow_info(tag, force) {
                info!(len = raw.len(), funcion = tag, "SysEx");
            } else {
                debug!(len = raw.len(), funcion = tag, "SysEx");
            }
        }
        let event = LiveEvent::parse(raw).context("Could not parse MIDI event")?;
        self.handle_event(stamp, event, force)
    }

    /// Handles an incoming MIDI event.
    pub fn handle_event(&self, stamp: u64, event: LiveEvent, force: bool) -> Result<()> {
        trace!(?event, "Handling");
        match event {
            LiveEvent::Midi { channel: _, message: MidiMessage::NoteOn { key, vel } } => {
                // See https://github.com/mixxxdj/mixxx/wiki/MIDI%20clock%20output
                // Modo FOLLOW (PC B): la sesion Link ya trae el tempo y el
                // transporte del master (PC A), aqui no se recalcula nada;
                // el resto del MIDI (notas, VU) SI se loguea igual que en el
                // maestro, con el mismo tope de 1 linea/segundo.
                if self.follow {
                    if key.as_int() == 0x32 && vel == 100 {
                        let bpm = {
                            let link = self.link.lock().unwrap();
                            let mut state = self.state.lock().unwrap();
                            link.capture_audio_session_state(&mut state);
                            let t = state.tempo();
                            link.commit_audio_session_state(&mut state);
                            t
                        };
                        let mut last_bpm = self.last_bpm.lock().unwrap();
                        if (bpm - *last_bpm).abs() > 0.3 {
                            *last_bpm = bpm;
                            info!(bpm = format!("{:.1}", bpm), funcion = "bpm", "Setting BPM");
                        }
                        if self.allow_info("beat", force) {
                            info!(stamp = %stamp, funcion = "beat", "Setting beat");
                        } else {
                            debug!(stamp = %stamp, funcion = "beat", "Setting beat");
                        }
                    } else if !matches!(key.as_int(), 0x30 | 0x32 | 0x34 | 0x36 | 0x37 | 0x38) {
                        // Notas y VU: SI se loguean en follow. (Antes este
                        // bloque salia con un `return Ok(())` ciego y el log
                        // `b` del follower no mostraba ni una nota; el tempo
                        // y el transporte ya los trae la sesion Link.)
                        let k = key.as_int();
                        if (0x40..=0x6C).contains(&k) {
                            if self.allow_info("vu", force) {
                                info!(key = k, vel = vel.as_int(), funcion = "vu", "VU");
                            } else {
                                debug!(key = k, vel = vel.as_int(), funcion = "vu", "VU");
                            }
                        } else if self.allow_info("note", force) {
                            info!(key = k, vel = vel.as_int(), funcion = "note", "Nota");
                        } else {
                            debug!(key = k, vel = vel.as_int(), funcion = "note", "Nota");
                        }
                    }
                    return Ok(());
                }
                match key.as_int() {
                    // Beat
                    0x32 if vel == 100 => {
                        // Mixxx does not expose a concept of bars, therefore
                        // we keep our own beat counter and force it with a
                        // quantum of 4 (4 beats per bar) so Link peers get a
                        // real bar/beat position instead of a constant reset.
                        // See https://ableton.github.io/link for details.
                        // We 'rudely' force the beat to unidirectionally bridge
                        // the Mixxx clock into the Link session. This also
                        // implies that only a single MIDIlink instance should
                        // run per session.
                        let quantum = 4.0;
                        let beat = {
                            let mut cnt = self.beat_count.lock().unwrap();
                            let b = *cnt as f64;
                            *cnt += 1;
                            b
                        };
                        let mut new_bpm: Option<f64> = None;
                        {
                            let mut last_guard = self.last_beat_stamp.lock().unwrap();
                            let last = *last_guard;
                            if last != 0 && stamp > last {
                                let delta = (stamp - last) as f64;
                                let mut base_guard = self.base_interval.lock().unwrap();
                                // Elegir el nuevo intervalo base por beat (us)
                                let candidate = if *base_guard <= 0.0 {
                                    if (80_000.0..=2_500_000.0).contains(&delta) { Some(delta) } else { None }
                                } else {
                                    // Si perdimos beats, delta es multiplo entero del intervalo real
                                    let k = ((delta / *base_guard).round() as i64).max(1);
                                    let est = delta / k as f64;
                                    if k <= 4 && ((est - *base_guard).abs() / *base_guard) < 0.25 {
                                        // Suavizado EMA fuerte: amortigua el jitter dibuja un BPM estable
                                        Some(*base_guard * 0.85 + est * 0.15)
                                    } else if (80_000.0..=2_500_000.0).contains(&delta) {
                                        // Cambio de tempo brusco
                                        Some(delta)
                                    } else {
                                        None
                                    }
                                };
                                if let Some(nb) = candidate {
                                    let bpm = 60_000_000.0 / nb;
                                    let mut last_bpm = self.last_bpm.lock().unwrap();
                                    if (*last_bpm - bpm).abs() > 0.4 {
                                        *last_bpm = bpm;
                                        new_bpm = Some(bpm);
                                    }
                                    *base_guard = nb;
                                }
                            }
                            *last_guard = stamp;
                        }
                        if let Some(bpm) = new_bpm {
                            self.log_bpm(bpm, "beat");
                            self.update_state(|state| state.set_tempo(bpm, stamp as i64));
                        }
                        if self.allow_info("beat", force) {
                            info!(stamp = %stamp, funcion = "beat", "Setting beat");
                        } else {
                            debug!(stamp = %stamp, funcion = "beat", "Setting beat");
                        }
                        self.update_state(|state| state.force_beat_at_time(beat, stamp, quantum));
                    },
                    // BPM
                    0x34 => {
                        let vel_val = vel.as_int() as f64;
                        if vel_val < 127.0 {
                            // Mixxx envia BPM-50; solo exacto si no satura
                            let bpm = vel_val + 50.0;
                            *self.base_interval.lock().unwrap() = 60_000_000.0 / bpm; // base exacta authoritative
                            *self.last_bpm.lock().unwrap() = bpm;
                            self.log_bpm(bpm, "midi");
                            self.update_state(|state| state.set_tempo(bpm, stamp as i64));
                        }
                        // vel == 127: saturado (BPM > 177), se usa el calculo por beats
                    },
                    // BPM exacto (2 bytes, resolucion 0.1): 0x36 = dato alto >>5, 0x37 = dato bajo &0x1f
                    0x36 => {
                        *self.pending_hi.lock().unwrap() = vel.as_int();
                    },
                    0x37 => {
                        let hi = *self.pending_hi.lock().unwrap();
                        *self.pending_hi.lock().unwrap() = 0;
                        let x_raw = ((hi as u16) << 5) | (vel.as_int() as u16);
                        let bpm = x_raw as f64 / 10.0;
                        if bpm > 10.0 && bpm < 500.0 {
                            *self.last_bpm.lock().unwrap() = bpm;
                            *self.base_interval.lock().unwrap() = 60_000_000.0 / bpm;
                            self.log_bpm(bpm, "exact");
                            self.update_state(|state| state.set_tempo(bpm, stamp as i64));
                        }
                    },
                    // Transport play/stop (nota 0x38 del mapping Mixxx): actualiza
                    // el transporte de la sesion Link (start/stop sync). El hilo del
                    // reloj lo convierte en MIDI Start (0xFA) / Stop (0xFC) local y
                    // el estado viaja a PC2 y a los demas peers por Link.
                    0x38 => {
                        let playing = vel.as_int() > 0;
                        info!(playing, funcion = "play", "Transport set (MIDI in)");
                        self.update_state(|state| state.set_is_playing(playing, stamp));
                    },
                    // Deck activo (nota 0x30 del mapping: vel = 100 + deck).
                    // midilink no lo consume, lo reenvia por UDP; se loguea
                    // para poder seguir los cambios de deck en el log.
                    0x30 => {
                        let deck = vel.as_int().saturating_sub(100);
                        info!(deck, funcion = "deck", "Deck change");
                    },
                    // Notas: VU (0x40-0x6C) y notas musicales. INFO con tope
                    // de 1 linea/seg para verlas sin --debug sin llenar /tmp.
                    _ => {
                        let k = key.as_int();
                        if (0x40..=0x6C).contains(&k) {
                            if self.allow_info("vu", force) {
                                info!(key = k, vel = vel.as_int(), funcion = "vu", "VU");
                            } else {
                                debug!(key = k, vel = vel.as_int(), funcion = "vu", "VU");
                            }
                        } else if self.allow_info("note", force) {
                            info!(key = k, vel = vel.as_int(), funcion = "note", "Nota");
                        } else {
                            debug!(key = k, vel = vel.as_int(), funcion = "note", "Nota");
                        }
                    },
                }
            },
            // Control change (CC): solo se observa (reenvio automatico).
            LiveEvent::Midi { channel: _, message: MidiMessage::Controller { controller, value } } => {
                if self.allow_info("cc", force) {
                    info!(
                        controller = controller.as_int(),
                        value = value.as_int(),
                        funcion = "cc",
                        "CC"
                    );
                } else {
                    debug!(
                        controller = controller.as_int(),
                        value = value.as_int(),
                        funcion = "cc",
                        "CC"
                    );
                }
            },
            // Polypressure (0xA0): modifica la velocidad de una nota.
            LiveEvent::Midi { channel: _, message: MidiMessage::Aftertouch { key, vel } } => {
                let (k, v) = (key.as_int(), vel.as_int());
                if self.allow_info("poly", force) {
                    info!(key = k, vel = v, funcion = "poly", "Poly aftertouch");
                } else {
                    debug!(key = k, vel = v, funcion = "poly", "Poly aftertouch");
                }
            },
            // Aftertouch de canal / channel pressure (0xD0).
            LiveEvent::Midi { channel: _, message: MidiMessage::ChannelAftertouch { vel } } => {
                let v = vel.as_int();
                if self.allow_info("press", force) {
                    info!(vel = v, funcion = "press", "Channel aftertouch");
                } else {
                    debug!(vel = v, funcion = "press", "Channel aftertouch");
                }
            },
            // Pitch bend (0xE0).
            LiveEvent::Midi { channel: _, message: MidiMessage::PitchBend { bend } } => {
                let b = bend.as_int();
                if self.allow_info("pitch", force) {
                    info!(bend = b, funcion = "pitch", "Pitch bend");
                } else {
                    debug!(bend = b, funcion = "pitch", "Pitch bend");
                }
            },
            // Program change (0xC0).
            LiveEvent::Midi { channel: _, message: MidiMessage::ProgramChange { program } } => {
                let p = program.as_int();
                if self.allow_info("program", force) {
                    info!(program = p, funcion = "program", "Program change");
                } else {
                    debug!(program = p, funcion = "program", "Program change");
                }
            },
            // Stop por note-off (por si el emisor no usa note-on con vel 0)
            LiveEvent::Midi { channel: _, message: MidiMessage::NoteOff { key, vel } } => {
                let k = key.as_int();
                if k == 0x38 && !self.follow {
                    info!(playing = false, funcion = "play", "Transport set (MIDI in)");
                    self.update_state(|state| state.set_is_playing(false, stamp));
                } else if self.allow_info("note", force) {
                    info!(key = k, vel = vel.as_int(), funcion = "note", "Nota off");
                } else {
                    debug!(key = k, vel = vel.as_int(), funcion = "note", "Nota off");
                }
            },
            _ => debug!(?event, "Ignoring MIDI event"),
        }

        Ok(())
    }

    /// Loguea el BPM solo cuando cambia de forma apreciable; el resto va a DEBUG
    /// para no llenar /tmp (tmpfs = RAM) en sesiones de muchas horas.
    fn log_bpm(&self, bpm: f64, src: &str) {
        let mut last = self.last_logged_bpm.lock().unwrap();
        if (*last - bpm).abs() > 0.3 {
            *last = bpm;
            info!(bpm = format!("{:.1}", bpm), src, funcion = "bpm", "Setting BPM");
        } else {
            debug!(bpm = format!("{:.1}", bpm), src, funcion = "bpm", "Setting BPM");
        }
    }

    fn update_state(&self, action: impl FnOnce(&mut SessionState)) {
        let link = self.link.lock().unwrap();
        let mut state = self.state.lock().unwrap();
        link.capture_audio_session_state(&mut state);
        action(&mut state);
        link.commit_audio_session_state(&mut state);
    }

    /// Beat manual (fuente manual): avanza la posicion de compas en Link
    /// (quantum 4) SIN recalcular el tempo, a diferencia del beat que llega
    /// de Mixxx, que estima el BPM por el intervalo entre beats.
    ///
    /// Lo usan el comando `BEAT` del puerto de control y el auto-beat del
    /// generador de reloj cuando la fuente es manual.
    pub fn manual_beat_tick(&self, stamp: u64, force: bool) {
        let quantum = 4.0;
        let beat = {
            let mut cnt = self.beat_count.lock().unwrap();
            let b = *cnt as f64;
            *cnt += 1;
            b
        };
        if self.allow_info("beat", force) {
            info!(beat, funcion = "beat", "Manual beat");
        } else {
            debug!(beat, funcion = "beat", "Manual beat");
        }
        self.update_state(|state| state.force_beat_at_time(beat, stamp, quantum));
    }

    /// BPM manual (UDP ctl / SETTEMPO): escribe el tempo en la sesion Link sin tocar beats.
    pub fn set_manual_tempo(&self, bpm: f64) -> bool {
        if !(10.0..500.0).contains(&bpm) {
            warn!(bpm = %bpm, funcion = "bpm", "Tempo fuera de rango (10-500)");
            return false;
        }
        info!(bpm = format!("{:.1}", bpm), src = "manual", funcion = "bpm", "Setting BPM");
        *self.base_interval.lock().unwrap() = 60_000_000.0 / bpm;
        *self.last_bpm.lock().unwrap() = bpm;
        self.update_state(|state| state.set_tempo(bpm, 1));
        true
    }
}

impl Drop for LinkAdapter {
    fn drop(&mut self) {
        info!("Disabling Link");
        if let Ok(link) = self.link.lock() {
            link.enable(false);
        }
    }
}
