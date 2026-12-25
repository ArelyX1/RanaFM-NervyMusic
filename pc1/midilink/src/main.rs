#[cfg(not(unix))]
compile_error!("MIDILink currently requires a Unix-like platform (e.g. macOS or Linux) since virtual MIDI ports are not supported on Windows");

mod adapter;

use std::{sync::{atomic::{AtomicBool, Ordering}, Arc}, thread, net::UdpSocket, time::{Duration, Instant}};

use anyhow::{anyhow, Result};
use clap::Parser;
use midir::{os::unix::{VirtualInput, VirtualOutput}, MidiInput, MidiOutput};
use tracing::{debug, info, level_filters::LevelFilter, warn};
use tracing_subscriber::EnvFilter;

use crate::adapter::LinkAdapter;

#[derive(Parser)]
#[command(version)]
struct Args {
    /// The name of the virtual MIDI input and output ports.
    #[arg(short, long, default_value = "Link")]
    name: String,
    /// Follow mode: let Ableton Link sync tempo from master peers (do not set tempo from MIDI).
    #[arg(long, default_value_t = false)]
    follow: bool,
    /// UDP target to forward raw MIDI events (master only; unused in follow mode).
    #[arg(long, default_value = "192.168.100.10:5006")]
    udp_target: String,
    /// UDP control port for SETTEMPO (manual BPM); 0 disables. Master only.
    #[arg(long, default_value_t = 9001)]
    ctl_port: u16,
    /// Optional initial BPM set at startup (master only).
    #[arg(long)]
    tempo: Option<f64>,
}

fn main() -> Result<()> {
    _ = dotenvy::dotenv();

    tracing_subscriber::fmt()
        .with_env_filter(EnvFilter::builder().with_default_directive(LevelFilter::INFO.into()).from_env()?)
        .init();

    let args = Args::parse();
    let mut adapter = LinkAdapter::new();
    adapter.follow = args.follow;
    if args.follow {
        info!("FOLLOW mode: tempo comes from Ableton Link session (master peers)");
    }
    // Tempo inicial manual (master) y puerto de control SETTEMPO (master)
    if let Some(t) = args.tempo {
        if !args.follow {
            adapter.set_manual_tempo(t);
        }
    }
    if !args.follow && args.ctl_port != 0 {
        let ctl_adapter = LinkAdapter::clone(&adapter);
        let ctl_port = args.ctl_port;
        thread::spawn(move || {
            let sock = match UdpSocket::bind(("0.0.0.0", ctl_port)) {
                Ok(s) => s,
                Err(e) => { warn!(port = ctl_port, %e, "No se pudo abrir puerto de control SETTEMPO"); return; }
            };
            info!(port = ctl_port, "SETTEMPO control listening (UDP)");
            let mut buf = [0u8; 256];
            loop {
                match sock.recv_from(&mut buf) {
                    Ok((n, addr)) => {
                        let txt = String::from_utf8_lossy(&buf[..n]);
                        match txt.trim().parse::<f64>() {
                            Ok(bpm) => {
                                if !ctl_adapter.set_manual_tempo(bpm) {
                                    // ya loguea fuera de rango
                                }
                                tracing::debug!("SETTEMPO from {}", addr);
                            }
                            Err(_) => tracing::warn!("SETTEMPO payload no numerico"),
                        }
                    }
                    Err(e) => warn!(%e, "SETTEMPO recv error"),
                }
            }
        });
    }
    let link_ref = Arc::clone(&adapter.link);
    let state_ref = Arc::clone(&adapter.state);

    // UDP socket for forwarding to the other peer (master only; follow mode does not forward)
    let udp_dest: Option<String> = if args.follow { None } else { Some(args.udp_target.clone()) };
    let udp = if args.follow { None } else { UdpSocket::bind("0.0.0.0:0").ok() };

    info!(name = %args.name, "Creating virtual MIDI ports");
    let midi_in = MidiInput::new("MIDILink input")?;
    let _conn_in = midi_in.create_virtual(
        &args.name,
        move |stamp, raw, _| {
            // Forward raw MIDI to the peer via UDP (master only)
            if let (Some(dest), Some(ref s)) = (&udp_dest, &udp) {
                match s.send_to(raw, dest) {
                    Ok(n) => debug!(n, "UDP sent"),
                    Err(e) => tracing::warn!(%e, "UDP send failed"),
                }
            }
            let result = adapter.handle_raw_event(stamp, raw);
            if let Err(e) = result {
                warn!(%e, "Error while handling event");
            }
        },
        ()
    ).map_err(|e| anyhow!("Could not create virtual input: {}", e))?;

    let midi_out = MidiOutput::new("MIDILink output")?;
    let mut conn_out = midi_out.create_virtual(&args.name)
        .map_err(|e| anyhow!("Could not create virtual output: {}", e))?;

    // Start MIDI Clock generator (24 PPQN) synced to Ableton Link
    let running_clock = Arc::new(AtomicBool::new(true));
    let running_clock_clone = running_clock.clone();
    thread::spawn(move || {
        info!("Starting MIDI Clock generator (24 PPQN)");
        // Send MIDI Start
        let _ = conn_out.send(&[0xFA]);
        let mut last_pulse = Instant::now();
        let mut current_bpm: f64 = 120.0;
        loop {
            if !running_clock_clone.load(Ordering::SeqCst) {
                break;
            }
            // Update BPM from Link
            {
                let link = link_ref.lock().unwrap();
                let mut state = state_ref.lock().unwrap();
                link.capture_audio_session_state(&mut state);
                let bpm = state.tempo();
                if bpm > 0.0 {
                    current_bpm = bpm;
                }
                link.commit_audio_session_state(&mut state);
            }
            // Calculate interval between pulses (24 PPQN)
            let interval_us = (60_000_000.0 / (current_bpm * 24.0)) as u64;
            let now = Instant::now();
            if now.duration_since(last_pulse) >= Duration::from_micros(interval_us) {
                // Send MIDI Clock (0xF8)
                let _ = conn_out.send(&[0xF8]);
                last_pulse = now;
            }
            thread::sleep(Duration::from_micros(100));
        }
        let _ = conn_out.send(&[0xFC]); // Stop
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
