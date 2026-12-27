#!/bin/bash
# Fuente de las senales del puente: conecta a Mixxx o deja solo lo manual.
# Uso: bash general/FUENTE.sh manual [bpm,play] | mixxx | status [host_pc1]
# Sin lista -> todas las funciones (all). El host sale de .env (RANAFM_*).
REPO="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO/general/env.sh"   # .env + alias AR3LYXL_* -> RANAFM_*
MODO="$1"
LISTA="$2"
HOST="${3:-${RANAFM_TEMPO_HOST:-$RANAFM_PC1_HOST}}"
if [ -z "$MODO" ]; then
  echo "Uso: $0 manual [bpm,play] | mixxx | status [host_pc1]"
  exit 1
fi
if [ -z "$HOST" ]; then
  echo "Falta RANAFM_PC1_HOST en .env (cp .env.example .env)" >&2
  exit 2
fi
PORT="${RANAFM_TEMPO_PORT:-9001}"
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
