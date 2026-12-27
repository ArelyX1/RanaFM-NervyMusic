#!/bin/bash
# FOLLOWER (pc2): Link -> MIDI Clock / synths / PD / Carla (uno por follower)
# Muestra los logs en vivo en esta terminal. Ctrl+C solo cierra el visor; midilink sigue corriendo.
REPO="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO/general/env.sh"   # .env + alias AR3LYXL_* -> RANAFM_*
BIN="$REPO/pc2/midilink"
REC="$REPO/pc2/recv_midi_udp.py"
LOG=/tmp/midilink_b.log
LOG_R=/tmp/midilink_udp_recv.log
MAX_LOG=$((5 * 1024 * 1024))  # 5 MB

pkill -9 -x midilink 2>/dev/null
pkill -9 -f 'recv_midi_udp.py' 2>/dev/null
pkill -9 -f 'tail -f /tmp/midilink_b.log' 2>/dev/null
pkill -9 -f 'CAP_LOG.sh' 2>/dev/null
sleep 1
# Rotacion simple de logs (tmpfs /tmp): evita llenar la RAM en sesiones largas
for f in "$LOG" "$LOG_R"; do
  if [ -f "$f" ] && [ "$(stat -c%s "$f" 2>/dev/null || echo 0)" -gt "$MAX_LOG" ]; then
    mv -f "$f" "$f.1"
  fi
  : > "$f"
done

setsid env RUST_LOG=midilink=info stdbuf -oL -eL "$BIN" --follow >> "$LOG" 2>&1 &
sleep 2
setsid stdbuf -oL -eL python3 "$REC" "${RANAFM_RELAY_PORT:-5006}" "MIDILink input:Link" >> "$LOG_R" 2>&1 &
setsid bash "$REPO/general/CAP_LOG.sh" "$MAX_LOG" "$LOG" "$LOG_R" >/dev/null 2>&1 &
sleep 2
echo "FOLLOWER (pc2) listo"
echo "--- logs en vivo (Ctrl+C para salir del visor) ---"
tail -f "$LOG"
