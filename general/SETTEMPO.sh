#!/bin/bash
# BPM manual sin cancion en Mixxx: se escribe en la sesion Link del maestro (PC1)
# Uso: bash general/SETTEMPO.sh <bpm> [host_pc1=192.168.100.14]
# Funciona desde PC1 o PC2 (LAN).
BPM="$1"
HOST="${2:-192.168.100.14}"
if [ -z "$BPM" ]; then
  echo "Uso: $0 <bpm> [host_pc1]"
  exit 1
fi
echo "$BPM" | nc -u -w1 "$HOST" 9001
echo "SETTEMPO $BPM -> $HOST:9001"
