use anyhow::{Context, Result};
use midly::{live::LiveEvent, MidiMessage};
use rusty_link::{AblLink, SessionState};
use std::sync::{Arc, Mutex};
use tracing::{debug, info, trace, warn};

#[derive(Clone)]
pub struct LinkAdapter {
    pub link: Arc<Mutex<AblLink>>,
    pub state: Arc<Mutex<SessionState>>,
    pub follow: bool,
    last_beat_stamp: Arc<Mutex<u64>>,
    base_interval: Arc<Mutex<f64>>,
    last_bpm: Arc<Mutex<f64>>,
    pending_hi: Arc<Mutex<u8>>,
}

impl LinkAdapter {
    /// Creates a new adapter that automatically connects to Ableton Link.
    pub fn new() -> Self {
        let link = AblLink::new(120.0);
        let state = SessionState::new();

        info!("Enabling Link");
        link.enable(true);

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
            pending_hi: Arc::new(Mutex::new(0)),
        }
    }

    /// Handles an incoming MIDI event in raw form.
    pub fn handle_raw_event(&mut self, stamp: u64, raw: &[u8]) -> Result<()> {
        let event = LiveEvent::parse(raw).context("Could not parse MIDI event")?;
        self.handle_event(stamp, event)
    }

    /// Handles an incoming MIDI event.
    pub fn handle_event(&mut self, stamp: u64, event: LiveEvent) -> Result<()> {
        trace!(?event, "Handling");
        match event {
            LiveEvent::Midi { channel: _, message: MidiMessage::NoteOn { key, vel } } => {
                // See https://github.com/mixxxdj/mixxx/wiki/MIDI%20clock%20output
                // Modo FOLLOW (PC B): la sesion Link ya trae el tempo del master
                // (PC A). No recalcular; solo mostrar el tempo de la sesion.
                if self.follow {
                    if key.as_int() == 0x32 && vel == 100 {
                        let bpm = {
                            let mut link = self.link.lock().unwrap();
                            let mut state = self.state.lock().unwrap();
                            link.capture_audio_session_state(&mut state);
                            let t = state.tempo();
                            link.commit_audio_session_state(&mut state);
                            t
                        };
                        let mut last_bpm = self.last_bpm.lock().unwrap();
                        if (bpm - *last_bpm).abs() > 0.3 {
                            *last_bpm = bpm;
                            info!(bpm = format!("{:.1}", bpm), "Setting BPM");
                        }
                        info!(stamp = %stamp, "Setting beat");
                    }
                    return Ok(());
                }
                match key.as_int() {
                    // Beat
                    0x32 if vel == 100 => {
                        // Mixxx does not expose a concept of bars, therefore
                        // we'll just use a quantum of 1 (i.e. a single beat).
                        // See https://ableton.github.io/link for details.
                        // We 'rudely' force the beat to unidirectionally bridge
                        // the Mixxx clock into the Link session. This also
                        // implies that only a single MIDIlink instance should
                        // run per session.
                        let beat = 0.0;
                        let quantum = 1.0;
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
                            info!(bpm = format!("{:.1}", bpm), src = "beat", "Setting BPM");
                            self.update_state(|state| state.set_tempo(bpm, stamp as i64));
                        }
                        info!(stamp = %stamp, "Setting beat");
                        self.update_state(|state| state.force_beat_at_time(beat, stamp, quantum));
                    },
                    // BPM
                    0x34 => {
                        let vel_val = vel.as_int() as f64;
                        if vel_val < 127.0 {
                            // Mixxx envia BPM-50; solo exacto si no satura
                            let bpm = vel_val + 50.0;
                            info!(bpm = %bpm, "Setting BPM");
                            {
                                let mut base_guard = self.base_interval.lock().unwrap();
                                *base_guard = 60_000_000.0 / bpm; // base exacta authoritative
                                let mut last_bpm = self.last_bpm.lock().unwrap();
                                *last_bpm = bpm;
                            }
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
                            info!(bpm = format!("{:.1}", bpm), src = "exact", "Setting BPM");
                            *self.base_interval.lock().unwrap() = 60_000_000.0 / bpm;
                            *self.last_bpm.lock().unwrap() = bpm;
                            self.update_state(|state| state.set_tempo(bpm, stamp as i64));
                        }
                    },
                    _ => debug!(?event, "Ignoring MIDI note event"),
                }
            },
            _ => debug!(?event, "Ignoring MIDI event"),
        }

        Ok(())
    }

    fn update_state(&self, action: impl FnOnce(&mut SessionState)) {
        let mut link = self.link.lock().unwrap();
        let mut state = self.state.lock().unwrap();
        link.capture_audio_session_state(&mut state);
        action(&mut state);
        link.commit_audio_session_state(&mut state);
    }

    /// BPM manual (UDP ctl / SETTEMPO): escribe el tempo en la sesion Link sin tocar beats.
    pub fn set_manual_tempo(&self, bpm: f64) -> bool {
        if !(10.0..500.0).contains(&bpm) {
            warn!(bpm = %bpm, "Tempo fuera de rango (10-500)");
            return false;
        }
        info!(bpm = format!("{:.1}", bpm), src = "manual", "Setting BPM");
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
