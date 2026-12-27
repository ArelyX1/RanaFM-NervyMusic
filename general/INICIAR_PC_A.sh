#!/bin/bash
# PC1 = MAESTRO: Mixxx -> Ableton Link -> UDP -> followers (N; hosts en .env)
# Muestra los logs en vivo en esta terminal. Ctrl+C solo cierra el visor; midilink sigue corriendo.
REPO="$(cd "$(dirname "$0")/.." && pwd)"
# Config de red desde .env (RANAFM_*): sin IPs hardcodeadas.
. "$REPO/general/env.sh"   # .env + alias AR3LYXL_* -> RANAFM_*
BIN="$REPO/pc1/midilink/target/release/midilink"
LOG=/tmp/midilink_a.log
MAX_LOG=$((5 * 1024 * 1024))  # 5 MB

if [ -z "$RANAFM_UDP_TARGETS" ]; then
  echo "Falta RANAFM_UDP_TARGETS en .env  (cp .env.example .env)" >&2
  exit 2
fi

pkill -9 -x midilink 2>/dev/null
pkill -9 -f 'tail -f /tmp/midilink_a.log' 2>/dev/null
pkill -9 -f 'CAP_LOG.sh' 2>/dev/null
sleep 1
# Rotacion simple: si el log anterior crecio mucho, se conserva una copia .1
if [ -f "$LOG" ] && [ "$(stat -c%s "$LOG" 2>/dev/null || echo 0)" -gt "$MAX_LOG" ]; then
  mv -f "$LOG" "$LOG.1"
fi
: > "$LOG"

# RUST_LOG=midilink=info evita debug por mensaje; reduce crecimiento del log.
setsid env RUST_LOG=midilink=info stdbuf -oL -eL "$BIN" --udp-target "$RANAFM_UDP_TARGETS" --ctl-port "${RANAFM_TEMPO_PORT:-9001}" >> "$LOG" 2>&1 &
setsid bash "$REPO/general/CAP_LOG.sh" "$MAX_LOG" "$LOG" >/dev/null 2>&1 &
sleep 2
echo "MAESTRO (pc1) listo | abrir Mixxx con preset 'MIDI for light' en Link"
echo "--- logs en vivo (Ctrl+C para salir del visor) ---"
tail -f "$LOG"
