#!/bin/bash
# BPM manual sin cancion en Mixxx: se escribe en la sesion Link del maestro (PC1)
# Uso: bash general/SETTEMPO.sh <bpm> [host_pc1]
# Funciona desde cualquier PC de la LAN. El host sale de .env (RANAFM_*).
REPO="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO/general/env.sh"   # .env + alias AR3LYXL_* -> RANAFM_*
BPM="$1"
HOST="${2:-${RANAFM_TEMPO_HOST:-$RANAFM_PC1_HOST}}"
if [ -z "$BPM" ]; then
  echo "Uso: $0 <bpm> [host_pc1]"
  exit 1
fi
if [ -z "$HOST" ]; then
  echo "Falta RANAFM_PC1_HOST en .env (cp .env.example .env)" >&2
  exit 2
fi
PORT="${RANAFM_TEMPO_PORT:-9001}"
echo "$BPM" | nc -u -w1 "$HOST" "$PORT"
echo "SETTEMPO $BPM -> $HOST:$PORT"
