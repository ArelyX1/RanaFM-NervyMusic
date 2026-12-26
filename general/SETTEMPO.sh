#!/bin/bash
# BPM manual sin cancion en Mixxx: se escribe en la sesion Link del maestro (PC1)
# Uso: bash general/SETTEMPO.sh <bpm> [host_pc1]
# Funciona desde cualquier PC de la LAN. El host sale de .env (AR3LYXL_*).
REPO="$(cd "$(dirname "$0")/.." && pwd)"
[ -f "$REPO/.env" ] && set -a && . "$REPO/.env" && set +a
BPM="$1"
HOST="${2:-${AR3LYXL_TEMPO_HOST:-$AR3LYXL_PC1_HOST}}"
if [ -z "$BPM" ]; then
  echo "Uso: $0 <bpm> [host_pc1]"
  exit 1
fi
if [ -z "$HOST" ]; then
  echo "Falta AR3LYXL_PC1_HOST en .env (cp .env.example .env)" >&2
  exit 2
fi
PORT="${AR3LYXL_TEMPO_PORT:-9001}"
echo "$BPM" | nc -u -w1 "$HOST" "$PORT"
echo "SETTEMPO $BPM -> $HOST:$PORT"
