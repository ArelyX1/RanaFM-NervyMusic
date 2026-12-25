#!/bin/bash
# PC2 (192.168.100.10) = FOLLOWER: Link -> MIDI Clock / synths / PD / Carla
# Muestra los logs en vivo en esta terminal. Ctrl+C solo cierra el visor; midilink sigue corriendo.
REPO="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$REPO/pc2/midilink"
REC="$REPO/pc2/recv_midi_udp.py"
LOG=/tmp/midilink_b.log
LOG_R=/tmp/midilink_udp_recv.log

pkill -9 -x midilink 2>/dev/null
pkill -9 -f 'recv_midi_udp.py' 2>/dev/null
pkill -9 -f 'tail -f /tmp/midilink_b.log' 2>/dev/null
sleep 1
: > "$LOG"
: > "$LOG_R"

setsid stdbuf -oL -eL "$BIN" --follow > "$LOG" 2>&1 &
sleep 2
setsid stdbuf -oL -eL python3 "$REC" 5006 "MIDILink input:Link" > "$LOG_R" 2>&1 &
sleep 2
echo "PC2 FOLLOWER listo"
echo "--- logs en vivo (Ctrl+C para salir del visor) ---"
tail -f "$LOG"
