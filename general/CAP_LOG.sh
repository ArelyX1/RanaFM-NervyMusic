#!/bin/bash
# Limita el tamano de los logs de midilink mientras el proceso sigue corriendo.
# /tmp suele ser tmpfs (RAM): un log sin limite crece consumiendo RAM con las horas.
# Uso: CAP_LOG.sh <max_bytes> <log1> [log2 ...]
MAX="$1"
shift
[ -n "$MAX" ] || exit 1
while true; do
    sleep 60
    for f in "$@"; do
        [ -f "$f" ] || continue
        sz=$(stat -c%s "$f" 2>/dev/null || echo 0)
        if [ "$sz" -gt "$MAX" ]; then
            : > "$f"
        fi
    done
done
