#!/bin/bash
# Fuente de las senales del puente: conecta a Mixxx o deja solo lo manual.
# Uso: bash general/FUENTE.sh manual [bpm,play] | mixxx | status [host_pc1]
# Sin lista -> todas las funciones (all). El host sale de .env (AR3LYXL_*).
REPO="$(cd "$(dirname "$0")/.." && pwd)"
[ -f "$REPO/.env" ] && set -a && . "$REPO/.env" && set +a
MODO="$1"
LISTA="$2"
HOST="${3:-${AR3LYXL_TEMPO_HOST:-$AR3LYXL_PC1_HOST}}"
if [ -z "$MODO" ]; then
  echo "Uso: $0 manual [bpm,play] | mixxx | status [host_pc1]"
  exit 1
fi
if [ -z "$HOST" ]; then
  echo "Falta AR3LYXL_PC1_HOST en .env (cp .env.example .env)" >&2
  exit 2
fi
PORT="${AR3LYXL_TEMPO_PORT:-9001}"
if [ "$MODO" = "status" ]; then
  CMD="SOURCE?"
else
  CMD="SOURCE $MODO $LISTA"
fi
RESP=$(echo "$CMD" | nc -u -w1 "$HOST" "$PORT" 2>/dev/null)
if [ -n "$RESP" ]; then
  echo "FUENTE $RESP -> $HOST:$PORT"
else
  echo "FUENTE '$CMD' sin respuesta -> $HOST:$PORT (¿midilink maestro corriendo?)"
  exit 1
fi
