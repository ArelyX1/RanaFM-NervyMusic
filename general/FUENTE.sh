#!/bin/bash
# Fuente de las senales del puente: conecta a Mixxx o deja solo lo manual.
# Uso: bash general/FUENTE.sh manual [bpm,play] | mixxx | status [host_pc1=192.168.100.14]
# Sin lista -> todas las funciones (all). Funciona desde PC1 o PC2 (LAN).
MODO="$1"
LISTA="$2"
HOST="${3:-192.168.100.14}"
if [ -z "$MODO" ]; then
  echo "Uso: $0 manual [bpm,play] | mixxx | status [host_pc1]"
  exit 1
fi
if [ "$MODO" = "status" ]; then
  CMD="SOURCE?"
else
  CMD="SOURCE $MODO $LISTA"
fi
RESP=$(echo "$CMD" | nc -u -w1 "$HOST" 9001 2>/dev/null)
if [ -n "$RESP" ]; then
  echo "FUENTE $RESP -> $HOST:9001"
else
  echo "FUENTE '$CMD' sin respuesta -> $HOST:9001 (¿midilink maestro corriendo?)"
  exit 1
fi
