#[cfg(not(unix))]
compile_error!("MIDILink currently requires a Unix-like platform (e.g. macOS or Linux) since virtual MIDI ports are not supported on Windows");

mod adapter;
mod source;

use std::{
    io::IsTerminal,
    net::UdpSocket,
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, Mutex,
    },
    thread,
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};

use anyhow::{anyhow, Result};
use clap::{Parser, ValueEnum};
use midir::{
    os::unix::{VirtualInput, VirtualOutput},
    MidiInput, MidiOutput, MidiOutputConnection,
};
use tracing::{debug, info, level_filters::LevelFilter, warn};
use tracing_subscriber::EnvFilter;

use crate::adapter::LinkAdapter;
use crate::source::{Function, SourceGate};

#[derive(Clone, Copy, PartialEq, Eq, ValueEnum)]
enum SourceArg {
    /// Senales desde la entrada MIDI de Mixxx.
    Mixxx,
    /// Senales solo desde comandos manuales (puerto de control).
    Manual,
}

#[derive(Parser)]
#[command(version)]
struct Args {
    /// The name of the virtual MIDI input and output ports.
    #[arg(short, long, default_value = "Link")]
    name: String,
    /// Follow mode: let Ableton Link sync tempo from master peers (do not set tempo from MIDI).
    #[arg(long, default_value_t = false)]
    follow: bool,
    /// UDP target(s) to forward raw MIDI events (master only; unused in follow mode).
    /// Lista separada por coma: el maestro reenvia el MIDI crudo a TODOS.
    /// Defecto: RANAFM_UDP_TARGETS (o .env via dotenvy; alias legado AR3LYXL_).
    #[arg(
        long,
        value_delimiter = ',',
        env = "RANAFM_UDP_TARGETS",
        value_name = "HOST:PUERTO",
    )]
    udp_target: Vec<String>,
    /// UDP control port for SETTEMPO/SOURCE (manual BPM and source toggle); 0 disables. Master only.
    #[arg(long, default_value_t = 9001)]
    ctl_port: u16,
    /// Optional initial BPM set at startup (master only).
    #[arg(long)]
    tempo: Option<f64>,
    /// Fuente de las senales: mixxx (entrada MIDI) o manual (comandos UDP de control).
    #[arg(long, value_enum, default_value = "mixxx")]
    source: SourceArg,
    /// Funciones en modo manual (separadas por coma); vacio o 'all' = todas. Requiere --source manual.
    #[arg(long, value_name = "LISTA")]
    only: Option<String>,
}

/// Pipeline compartido por el callback de entrada, el hilo de control UDP y
/// el generador de reloj: reenvio al peer (maestro), adaptador Link y
/// re-emision local del MIDI crudo.
struct Pipeline {
    adapter: LinkAdapter,
    gate: SourceGate,
    udp: Option<(UdpSocket, Vec<String>)>,
    out: Arc<Mutex<MidiOutputConnection>>,
}

impl Pipeline {
    /// Entrada MIDI desde el puerto virtual (Mixxx): aplica el gate de
    /// fuente (las funciones manuales ignoran a Mixxx) y procesa.
    fn handle_input(&self, stamp: u64, raw: &[u8]) {
        let f = source::classify(raw);
        if !self.gate.mixxx_controls(f) {
            debug!(funcion = f.name(), "Entrada ignorada (fuente manual)");
            return;
        }
        self.process(stamp, raw);
    }

    /// Pipeline completo de un mensaje MIDI crudo: UDP al peer, adaptador
    /// Link y re-emision a la salida local (salvo notas del protocolo).
    ///
    /// `force`: true cuando el mensaje viene del puerto de control (comando
    /// manual): su log no lleva tope, el usuario siempre ve lo que mando.
    fn process_inner(&self, stamp: u64, raw: &[u8], force: bool) {
        // Forward raw MIDI to every configured peer via UDP (master only)
        if let Some((sock, dests)) = &self.udp {
            for dest in dests {
                match sock.send_to(raw, dest.as_str()) {
                    Ok(n) => debug!(n, dest = %dest, "UDP sent"),
                    Err(e) => tracing::warn!(%e, dest = %dest, "UDP send failed"),
                }
            }
        }
        if let Err(e) = self.adapter.handle_raw_event(stamp, raw, force) {
            warn!(%e, "Error while handling event");
        }
        // Re-emitir el MIDI hacia la salida local: asi VU, MTC, notes, CC etc.
        // llegan a las apps de este PC. Las notas reservadas del protocolo
        // del puente (deck/beat/BPM/play) NO se re-emiten para no crear
        // bucles ni spamear notas a los synths.
        if !is_bridge_protocol(raw) {
            if let Ok(mut out) = self.out.lock() {
                if let Err(e) = out.send(raw) {
                    debug!(%e, "MIDI output send failed");
                }
            }
        }
    }

    /// Entrada desde el puerto MIDI (Mixxx u otra app): log con tope normal.
    fn process(&self, stamp: u64, raw: &[u8]) {
        self.process_inner(stamp, raw, false)
    }

    /// Inyeccion desde el puerto de control (comando manual): log sin tope.
    fn process_ctl(&self, stamp: u64, raw: &[u8]) {
        self.process_inner(stamp, raw, true)
    }
}

fn main() -> Result<()> {
    _ = dotenvy::dotenv();
    // Prefijo nuevo RANAFM_* con alias al antiguo AR3LYXL_* (.env viejos).
    if std::env::var("RANAFM_UDP_TARGETS").is_err() {
        if let Ok(v) = std::env::var("AR3LYXL_UDP_TARGETS") {
            std::env::set_var("RANAFM_UDP_TARGETS", v);
        }
    }

    // ANSI solo si la salida es una terminal: en /tmp (via services) el log
    // queda limpio para poder filtrarlo con `rana logs show|grep`.
    tracing_subscriber::fmt()
        .with_env_filter(EnvFilter::builder().with_default_directive(LevelFilter::INFO.into()).from_env()?)
        .with_ansi(std::io::stdout().is_terminal())
        .init();

    let args = Args::parse();

    // Fuente de las senales (toggle Mixxx <-> manual). Sin lista -> all.
    let manual = args.source == SourceArg::Manual;
    let mut funcs_mask = source::all_mask();
    if let Some(spec) = &args.only {
        if manual {
            funcs_mask = source::parse_list(spec).map_err(|e| anyhow!(e))?;
        } else {
            warn!("--only ignorado: requiere --source manual");
        }
    }
    let gate = SourceGate::new(manual, funcs_mask);

    let mut adapter = LinkAdapter::new();
    adapter.follow = args.follow;
    if args.follow {
        info!("FOLLOW mode: tempo comes from Ableton Link session (master peers)");
    }
    // Tempo inicial manual (master)
    if let Some(t) = args.tempo {
        if !args.follow {
            adapter.set_manual_tempo(t);
        }
    }
    info!(fuente = %gate.describe(), funcion = "fuente", "Fuente de senales");

    let link_ref = Arc::clone(&adapter.link);
    let state_ref = Arc::clone(&adapter.state);

    // UDP socket for forwarding raw MIDI to N followers (master only; follow mode does not forward)
    let udp_targets: Vec<String> = args
        .udp_target
        .iter()
        .map(|t| t.trim().to_string())
        .filter(|t| !t.is_empty())
        .collect();
    let udp = if args.follow {
        None
    } else if udp_targets.is_empty() {
        warn!(
            "Sin destinos UDP (--udp-target / RANAFM_UDP_TARGETS): \
             el MIDI crudo no se reenviara a ningun follower"
        );
        None
    } else {
        info!(targets = %udp_targets.join(", "), "UDP forward (N followers)");
        UdpSocket::bind("0.0.0.0:0")
            .ok()
            .map(|s| (s, udp_targets))
    };

    info!(name = %args.name, "Creating virtual MIDI ports");
    // La salida se crea ANTES de la entrada y se comparte via Arc<Mutex<..>>
    // para poder re-emitar el MIDI de entrada (VU, MTC, notes, CC...) y para
    // que el generador de reloj envie tambien Start/Stop (0xFA/0xFC).
    let midi_out = MidiOutput::new("MIDILink output")?;
    let conn_out = Arc::new(Mutex::new(
        midi_out
            .create_virtual(&args.name)
            .map_err(|e| anyhow!("Could not create virtual output: {}", e))?,
    ));

    let pipeline = Arc::new(Pipeline {
        adapter,
        gate: gate.clone(),
        udp,
        out: Arc::clone(&conn_out),
    });

    // Puerto de control (solo maestro): SETTEMPO + toggle de fuente + emision
    // manual. Los numeros sueltos (SETTEMPO.sh) no responden, por compat.
    if !args.follow && args.ctl_port != 0 {
        let p = Arc::clone(&pipeline);
        let ctl_port = args.ctl_port;
        thread::spawn(move || {
            let sock = match UdpSocket::bind(("0.0.0.0", ctl_port)) {
                Ok(s) => s,
                Err(e) => {
                    warn!(port = ctl_port, %e, "No se pudo abrir puerto de control");
                    return;
                }
            };
            info!(port = ctl_port, "Control listening (UDP)");
            let mut buf = [0u8; 512];
            loop {
                match sock.recv_from(&mut buf) {
                    Ok((n, addr)) => {
                        let txt = String::from_utf8_lossy(&buf[..n]);
                        // Tag de funcion del comando (source, bpm, note...) para filtrar el log
                        let funcion = txt
                            .split_whitespace()
                            .next()
                            .unwrap_or("")
                            .to_lowercase();
                        match handle_ctl(&p, &txt) {
                            Some(reply) => {
                                if reply.starts_with("ERR") {
                                    warn!(%addr, cmd = %txt.trim(), %reply, funcion = %funcion, "CTL");
                                } else {
                                    debug!(%addr, cmd = %txt.trim(), %reply, funcion = %funcion, "CTL");
                                }
                                if let Err(e) = sock.send_to(reply.as_bytes(), addr) {
                                    debug!(%e, "CTL reply failed");
                                }
                            }
                            None => debug!(%addr, bpm = %txt.trim(), funcion = "bpm", "SETTEMPO"),
                        }
                    }
                    Err(e) => warn!(%e, "control recv error"),
                }
            }
        });
    }

    let midi_in = MidiInput::new("MIDILink input")?;
    let p_in = Arc::clone(&pipeline);
    let _conn_in = midi_in.create_virtual(
        &args.name,
        move |stamp, raw, _| p_in.handle_input(stamp, raw),
        (),
    ).map_err(|e| anyhow!("Could not create virtual input: {}", e))?;

    // Start MIDI Clock generator (24 PPQN) synced to Ableton Link
    let running_clock = Arc::new(AtomicBool::new(true));
    let running_clock_clone = running_clock.clone();
    let conn_out_clock = Arc::clone(&conn_out);
    let p_clock = Arc::clone(&pipeline);
    thread::spawn(move || {
        info!("Starting MIDI Clock generator (24 PPQN)");
        // Send MIDI Start
        let _ = conn_out_clock.lock().unwrap().send(&[0xFA]);
        let mut last_pulse = Instant::now();
        let mut last_tempo_check = last_pulse;
        let mut last_auto_beat = Instant::now();
        let mut current_bpm: f64 = 120.0;
        let mut last_playing = false;
        // Tempo ya logueado en modo follow (para registrar cambios de la sesion)
        let mut last_logged_bpm: Option<f64> = None;
        loop {
            if !running_clock_clone.load(Ordering::SeqCst) {
                break;
            }
            let now = Instant::now();
            // Consultar Link a 100 Hz basta para el tempo, evita 10.000 capturas/commits
            // por segundo (menos CPU y menos contencion con el callback MIDI).
            if now.duration_since(last_tempo_check) >= Duration::from_millis(10) {
                last_tempo_check = now;
                let link = link_ref.lock().unwrap();
                let mut state = state_ref.lock().unwrap();
                link.capture_audio_session_state(&mut state);
                let bpm = state.tempo();
                if bpm > 0.0 {
                    current_bpm = bpm;
                }
                // Transporte de la sesion (play/stop via Link start/stop sync)
                let playing = state.is_playing();
                link.commit_audio_session_state(&mut state);
                // Modo FOLLOW: el tempo de la sesion lo pone el maestro (Link),
                // asi que el cambio solo se ve al sonar. Lo registramos aqui:
                // es el unico sitio donde un `rana tempo` del maestro deja
                // rastro en el log del follower.
                if p_clock.adapter.follow && bpm > 0.0 {
                    match last_logged_bpm {
                        None => last_logged_bpm = Some(bpm),
                        Some(prev) if (bpm - prev).abs() > 0.3 => {
                            last_logged_bpm = Some(bpm);
                            info!(bpm = format!("{bpm:.1}"), funcion = "bpm", "Setting BPM");
                        }
                        _ => {}
                    }
                }
                if playing != last_playing {
                    last_playing = playing;
                    last_auto_beat = now; // el primer beat manual llega tras un intervalo
                    let msg = if playing { 0xFA } else { 0xFC };
                    let _ = conn_out_clock.lock().unwrap().send(&[msg]);
                    info!(playing, funcion = "play", "Transport -> MIDI {}", if playing { "Start" } else { "Stop" });
                }
            }
            // Auto-beat: en fuente manual con 'beat' en la lista, la posicion
            // de compas avanza sola al tempo de la sesion (Mixxx no esta
            // mandando beats). Si 'beat' sigue en Mixxx, no interviene.
            if p_clock.gate.is_manual()
                && p_clock.gate.manual_controls(Function::Beat)
                && last_playing
            {
                let interval = Duration::from_secs_f64((60.0 / current_bpm).max(0.05));
                if now.duration_since(last_auto_beat) >= interval {
                    last_auto_beat = now;
                    p_clock.adapter.manual_beat_tick(now_micros(), false);
                }
            }
            // Calculate interval between pulses (24 PPQN)
            let interval_us = (60_000_000.0 / (current_bpm * 24.0)) as u64;
            if now.duration_since(last_pulse) >= Duration::from_micros(interval_us) {
                // Send MIDI Clock (0xF8)
                let _ = conn_out_clock.lock().unwrap().send(&[0xF8]);
                last_pulse = now;
            }
            thread::sleep(Duration::from_micros(100));
        }
        let _ = conn_out_clock.lock().unwrap().send(&[0xFC]); // Stop
    });

    info!("Waiting for input...");

    let running = Arc::new(AtomicBool::new(true));

    {
        let running = running.clone();
        let running_clock = running_clock.clone();
        let main_thread = thread::current();
        ctrlc::set_handler(move || {
            running.store(false, Ordering::SeqCst);
            running_clock.store(false, Ordering::SeqCst);
            main_thread.unpark();
        })?;
    }

    while running.load(Ordering::SeqCst) {
        thread::park();
    }

    info!("Exiting...");
    Ok(())
}

/// Maneja un comando del puerto de control UDP.
///
/// Devuelve `Some(reply)` con la respuesta `OK ...`/`ERR ...` para el
/// remitente, o `None` cuando no debe responder (numero suelto = SETTEMPO
/// legacy, que usa `nc -u` sin leer respuesta).
fn handle_ctl(p: &Pipeline, txt: &str) -> Option<String> {
    let txt = txt.trim();
    if txt.is_empty() {
        return Some("ERR comando vacio".into());
    }
    // Legacy: un numero suelto es SETTEMPO (sin respuesta, como siempre).
    if let Ok(bpm) = txt.parse::<f64>() {
        p.adapter.set_manual_tempo(bpm);
        return None;
    }
    let mut it = txt.split_whitespace();
    let head = it.next().unwrap_or("");
    let rest: Vec<&str> = it.collect();
    match head.to_uppercase().as_str() {
        "PING" => Some("OK PONG".into()),
        "SOURCE?" => Some(format!("OK {}", p.gate.describe())),
        "SOURCE" => {
            let arg = rest.first().map(|s| s.to_lowercase()).unwrap_or_default();
            match arg.as_str() {
                "mixxx" => {
                    p.gate.set(false, source::all_mask());
                    info!(fuente = %p.gate.describe(), funcion = "fuente", "Fuente de senales");
                    Some("OK mixxx".into())
                }
                "manual" => {
                    let spec = rest[1..].join(" ");
                    match source::parse_list(&spec) {
                        Ok(mask) => {
                            p.gate.set(true, mask);
                            info!(fuente = %p.gate.describe(), funcion = "fuente", "Fuente de senales");
                            Some(format!("OK {}", p.gate.describe()))
                        }
                        Err(e) => Some(format!("ERR {e}")),
                    }
                }
                _ => Some("ERR uso: SOURCE mixxx | SOURCE manual [lista] | SOURCE?".into()),
            }
        }
        "BPM" => {
            if let Some(err) = gate_err(p, Function::Bpm, "BPM") {
                return Some(err);
            }
            let raw = rest.first().copied().unwrap_or("");
            match raw.parse::<f64>() {
                Ok(v) if p.adapter.set_manual_tempo(v) => Some(format!("OK BPM {v}")),
                Ok(v) => Some(format!("ERR BPM {v} fuera de rango (10-500)")),
                Err(_) => Some("ERR uso: BPM <10-500>".into()),
            }
        }
        "PLAY" | "STOP" => {
            if let Some(err) = gate_err(p, Function::Play, head) {
                return Some(err);
            }
            let vel = if head.eq_ignore_ascii_case("play") { 127 } else { 0 };
            p.process_ctl(now_micros(), &[0x90, 0x38, vel]);
            Some(format!("OK {}", head.to_uppercase()))
        }
        "BEAT" => {
            if let Some(err) = gate_err(p, Function::Beat, "BEAT") {
                return Some(err);
            }
            // Avanza solo la posición de compas; no recalcula tempo.
            p.adapter.manual_beat_tick(now_micros(), true);
            Some("OK BEAT".into())
        }
        "DECK" => {
            if let Some(err) = gate_err(p, Function::Deck, "DECK") {
                return Some(err);
            }
            let id = match num_arg(rest.first().copied(), "deck", 15) {
                Ok(v) => v,
                Err(e) => return Some(format!("ERR uso: DECK <0-15> ({e})")),
            };
            // Igual que el mapping: dato en la velocidad (0x64 + deck).
            p.process_ctl(now_micros(), &[0x90, 0x30, 0x64 + id]);
            Some("OK DECK".into())
        }
        "NOTE" => {
            if let Some(err) = gate_err(p, Function::Note, "NOTE") {
                return Some(err);
            }
            let (key, vel, ch) = match note_args(&rest) {
                Ok(v) => v,
                Err(e) => return Some(format!("ERR {e}")),
            };
            if is_protocol_key(key) {
                return Some(format!(
                    "ERR key 0x{key:02X} reservada del protocolo (usa play/stop, beat, bpm o deck)"
                ));
            }
            p.process_ctl(now_micros(), &[0x90 | (ch & 0x0F), key, vel]);
            Some("OK NOTE".into())
        }
        "NOTEOFF" => {
            if let Some(err) = gate_err(p, Function::Note, "NOTEOFF") {
                return Some(err);
            }
            // uso: <key> [vel] [canal]  (vel por defecto 64)
            if rest.is_empty() || rest.len() > 3 {
                return Some("ERR uso: NOTEOFF <key> [vel 0-127] [canal 0-15]".into());
            }
            let key = match num_arg(rest.first().copied(), "key", 127) {
                Ok(v) => v,
                Err(e) => return Some(format!("ERR uso: NOTEOFF <key> ({e})")),
            };
            if is_protocol_key(key) {
                return Some(format!("ERR key 0x{key:02X} reservada del protocolo"));
            }
            let vel = if rest.len() >= 2 {
                match num_arg(rest.get(1).copied(), "vel", 127) {
                    Ok(v) => v,
                    Err(e) => return Some(format!("ERR uso: NOTEOFF <key> [vel] ({e})")),
                }
            } else {
                64
            };
            let ch = match optional_channel(rest.get(2).copied()) {
                Ok(v) => v,
                Err(e) => return Some(e),
            };
            p.process_ctl(now_micros(), &[0x80 | (ch & 0x0F), key, vel]);
            Some("OK NOTEOFF".into())
        }
        "POLY" => {
            if let Some(err) = gate_err(p, Function::Note, "POLY") {
                return Some(err);
            }
            // polypressure: <key> <vel> [canal]
            let (key, vel, ch) = match note_args(&rest) {
                Ok(v) => v,
                Err(e) => return Some(format!("ERR uso: POLY <key> <vel> [canal] ({e})")),
            };
            if is_protocol_key(key) {
                return Some(format!("ERR key 0x{key:02X} reservada del protocolo"));
            }
            p.process_ctl(now_micros(), &[0xA0 | (ch & 0x0F), key, vel]);
            Some("OK POLY".into())
        }
        "PITCH" => {
            if let Some(err) = gate_err(p, Function::Midi, "PITCH") {
                return Some(err);
            }
            // pitch bend: <-8192..8191> [canal] -> 14 bits (0 = -8192, 16383 = +8191)
            let val = match i16_arg(rest.first().copied(), "pitch", -8192, 8191) {
                Ok(v) => v,
                Err(e) => return Some(format!("ERR uso: PITCH <-8192..8191> [canal] ({e})")),
            };
            let ch = match optional_channel(rest.get(1).copied()) {
                Ok(v) => v,
                Err(e) => return Some(e),
            };
            let u = (val as i32 + 8192) as u16;
            p.process_ctl(
                now_micros(),
                &[0xE0 | (ch & 0x0F), (u & 0x7F) as u8, ((u >> 7) & 0x7F) as u8],
            );
            Some(format!("OK PITCH {val}"))
        }
        "PRESS" => {
            if let Some(err) = gate_err(p, Function::Midi, "PRESS") {
                return Some(err);
            }
            // channel pressure (aftertouch de canal): <0-127> [canal]
            let val = match num_arg(rest.first().copied(), "valor", 127) {
                Ok(v) => v,
                Err(e) => return Some(format!("ERR uso: PRESS <0-127> [canal] ({e})")),
            };
            let ch = match optional_channel(rest.get(1).copied()) {
                Ok(v) => v,
                Err(e) => return Some(e),
            };
            p.process_ctl(now_micros(), &[0xD0 | (ch & 0x0F), val]);
            Some(format!("OK PRESS {val}"))
        }
        "PROGRAM" => {
            if let Some(err) = gate_err(p, Function::Midi, "PROGRAM") {
                return Some(err);
            }
            // program change: <0-127> [canal]
            let val = match num_arg(rest.first().copied(), "programa", 127) {
                Ok(v) => v,
                Err(e) => return Some(format!("ERR uso: PROGRAM <0-127> [canal] ({e})")),
            };
            let ch = match optional_channel(rest.get(1).copied()) {
                Ok(v) => v,
                Err(e) => return Some(e),
            };
            p.process_ctl(now_micros(), &[0xC0 | (ch & 0x0F), val]);
            Some(format!("OK PROGRAM {val}"))
        }
        "SYSEX" => {
            if let Some(err) = gate_err(p, Function::Midi, "SYSEX") {
                return Some(err);
            }
            let bytes = match parse_hex(&rest.join(""), 240) {
                Ok(v) => v,
                Err(e) => return Some(format!("ERR SYSEX {e} (uso: F0 ... F7 en hex)")),
            };
            if bytes.first() != Some(&0xF0) || bytes.last() != Some(&0xF7) {
                return Some("ERR SYSEX: debe empezar por F0 y terminar en F7".into());
            }
            p.process_ctl(now_micros(), &bytes);
            Some(format!("OK SYSEX {} bytes", bytes.len()))
        }
        "RAW" => {
            if let Some(err) = gate_err(p, Function::Midi, "RAW") {
                return Some(err);
            }
            // Modo experto: inyecta bytes MIDI tal cual (el puente los
            // reenvia por UDP, los adapta a Link y los re-emite en local).
            let bytes = match parse_hex(&rest.join(""), 240) {
                Ok(v) => v,
                Err(e) => return Some(format!("ERR RAW {e} (uso: hex, ej. '90 3C 64')")),
            };
            p.process_ctl(now_micros(), &bytes);
            Some(format!("OK RAW {} bytes", bytes.len()))
        }
        "CC" => {
            if let Some(err) = gate_err(p, Function::Cc, "CC") {
                return Some(err);
            }
            let (ctrl, val, ch) = match note_args(&rest) {
                Ok(v) => v,
                Err(e) => return Some(format!("ERR uso: CC <ctrl> <valor> [canal] ({e})")),
            };
            p.process_ctl(now_micros(), &[0xB0 | (ch & 0x0F), ctrl, val]);
            Some("OK CC".into())
        }
        "VU" => {
            if let Some(err) = gate_err(p, Function::Vu, "VU") {
                return Some(err);
            }
            let (key, val, ch) = match note_args(&rest) {
                Ok(v) => v,
                Err(e) => return Some(format!("ERR uso: VU <0x40-0x6C> <valor> [canal] ({e})")),
            };
            if !(0x40..=0x6C).contains(&key) {
                return Some(format!("ERR VU: key {key} fuera de 0x40-0x6C"));
            }
            p.process_ctl(now_micros(), &[0x90 | (ch & 0x0F), key, val]);
            Some("OK VU".into())
        }
        "MTC" => {
            if let Some(err) = gate_err(p, Function::Mtc, "MTC") {
                return Some(err);
            }
            let spec = rest.join("");
            match parse_mtc(&spec) {
                Ok(sysex) => {
                    p.process_ctl(now_micros(), &sysex);
                    Some("OK MTC".into())
                }
                Err(e) => Some(e),
            }
        }
        _ => Some(format!(
            "ERR comando no valido: '{head}' (PING, SOURCE, BPM, PLAY, STOP, BEAT, DECK, \
             NOTE, NOTEOFF, CC, VU, MTC, POLY, PITCH, PRESS, PROGRAM, SYSEX, RAW)"
        )),
    }
}

/// `None` si la funcion es manual; `Some(ERR ...)` con el motivo si no.
fn gate_err(p: &Pipeline, f: Function, cmd: &str) -> Option<String> {
    if p.gate.manual_controls(f) {
        return None;
    }
    if p.gate.is_manual() {
        Some(format!(
            "ERR '{cmd}' requiere la funcion '{}' en la lista manual (fuente: {})",
            f.name(),
            p.gate.describe()
        ))
    } else {
        Some(format!(
            "ERR fuente=mixxx; cambia con 'SOURCE manual' o 'SOURCE manual {}'",
            f.name()
        ))
    }
}

/// Notas reservadas del protocolo interno del puente (deck, beat, bpm, play).
fn is_protocol_key(key: u8) -> bool {
    [0x30, 0x32, 0x34, 0x36, 0x37, 0x38].contains(&key)
}

/// Canal opcional al final de un comando: ausente -> 0.
fn optional_channel(tok: Option<&str>) -> Result<u8, String> {
    match tok {
        None => Ok(0),
        Some(t) => {
            let v: u8 = t
                .parse()
                .map_err(|_| format!("canal no valido: '{t}'"))?;
            if v > 15 {
                return Err(format!("canal fuera de rango 0-15: {v}"));
            }
            Ok(v)
        }
    }
}

/// Entero con signo en rango (para PITCH: -8192..8191).
fn i16_arg(tok: Option<&str>, label: &str, lo: i32, hi: i32) -> Result<i16, String> {
    let raw = tok.ok_or_else(|| format!("falta {label}"))?;
    let v: i32 = raw
        .parse()
        .map_err(|_| format!("{label} no valido: '{raw}'"))?;
    if !(lo..=hi).contains(&v) {
        return Err(format!("{label} fuera de rango {lo}-{hi}: {v}"));
    }
    Ok(v as i16)
}

/// Parsea hex con o sin separadores (`"F0 7E F7"`, `"f07ef7"`) a bytes.
fn parse_hex(spec: &str, max_bytes: usize) -> Result<Vec<u8>, String> {
    let clean: String = spec
        .chars()
        .filter(|c| !c.is_whitespace() && *c != ':' && *c != '-')
        .collect();
    if clean.is_empty() {
        return Err("hex vacio".into());
    }
    if clean.len() % 2 != 0 {
        return Err(format!("longitud impar: '{spec}'"));
    }
    if clean.len() / 2 > max_bytes {
        return Err(format!("demasiado largo (max {max_bytes} bytes)"));
    }
    (0..clean.len())
        .step_by(2)
        .map(|i| {
            u8::from_str_radix(&clean[i..i + 2], 16)
                .map_err(|_| format!("hex invalido: '{spec}'"))
        })
        .collect()
}

/// Parsea `<0-127> [0-127] [canal 0-15]` para NOTE/CC/VU.
fn note_args(rest: &[&str]) -> Result<(u8, u8, u8), String> {
    if rest.len() < 2 || rest.len() > 3 {
        return Err("uso: <a> <b> [canal 0-15]".into());
    }
    let a = num_arg(rest.first().copied(), "valor", 127)?;
    let b = num_arg(rest.get(1).copied(), "valor", 127)?;
    let ch = if rest.len() == 3 {
        num_arg(rest.get(2).copied(), "canal", 15)?
    } else {
        0
    };
    Ok((a, b, ch))
}

fn num_arg(tok: Option<&str>, label: &str, max: u8) -> Result<u8, String> {
    let raw = tok.ok_or_else(|| format!("falta {label}"))?;
    let v: u8 = raw
        .parse()
        .map_err(|_| format!("{label} no valido: '{raw}'"))?;
    if v > max {
        return Err(format!("{label} fuera de rango 0-{max}: {v}"));
    }
    Ok(v)
}

/// MTC fullframe `hh:mm:ss:ff` -> sysex (25 fps, igual que el mapping).
fn parse_mtc(spec: &str) -> Result<Vec<u8>, String> {
    let parts: Vec<&str> = spec.split(':').collect();
    if parts.len() != 4 {
        return Err("ERR uso: MTC <hh:mm:ss:ff> (ej. 00:01:23:04)".into());
    }
    let mut n = [0u8; 4];
    for (i, p) in parts.iter().enumerate() {
        n[i] = p
            .parse()
            .map_err(|_| format!("ERR MTC invalido: '{spec}'"))?;
    }
    if n[0] > 23 || n[1] > 59 || n[2] > 59 || n[3] > 29 {
        return Err(format!("ERR MTC fuera de rango: '{spec}'"));
    }
    Ok(vec![0xF0, 0x7F, 0x7F, 0x01, 0x01, 0x20 | (n[0] & 0x1F), n[1], n[2], n[3], 0xF7])
}

/// Timestamp en microsegundos (mismo reloj que los stamps de midir/ALSA) para
/// los mensajes generados por comandos manuales.
fn now_micros() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_micros() as u64)
        .unwrap_or(0)
}

/// Notas reservadas del protocolo interno del puente (deck change, beat, BPM
/// y play/stop). Se consumen por midilink pero NO se re-emiten a la salida
/// local: asi no se crea un bucle con el emisor y los synths/agents de PC2
/// no reciben notas falsas (p.ej. el beat a cada pulso).
fn is_bridge_protocol(raw: &[u8]) -> bool {
    if raw.len() < 2 {
        return false;
    }
    match raw[0] & 0xF0 {
        0x80 | 0x90 => matches!(raw[1], 0x30 | 0x32 | 0x34 | 0x36 | 0x37 | 0x38),
        _ => false,
    }
}
