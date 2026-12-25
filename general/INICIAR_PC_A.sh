#!/bin/bash
# PC1 (192.168.100.14) = MAESTRO: Mixxx -> Ableton Link -> UDP -> PC2
# Muestra los logs en vivo en esta terminal. Ctrl+C solo cierra el visor; midilink sigue corriendo.
REPO="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$REPO/pc1/midilink/target/release/midilink"
LOG=/tmp/midilink_a.log

pkill -9 -x midilink 2>/dev/null
pkill -9 -f 'tail -f /tmp/midilink_a.log' 2>/dev/null
sleep 1
: > "$LOG"

setsid stdbuf -oL -eL "$BIN" --udp-target 192.168.100.10:5006 --ctl-port 9001 > "$LOG" 2>&1 &
sleep 2
echo "PC1 MAESTRO listo | abrir Mixxx con preset 'MIDI for light' en Link"
echo "--- logs en vivo (Ctrl+C para salir del visor) ---"
tail -f "$LOG"
