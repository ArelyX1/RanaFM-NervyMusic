#!/bin/bash
# Detiene midilink y el visor de logs en PC1
pkill -9 -x midilink 2>/dev/null
pkill -9 -f 'tail -f /tmp/midilink_a.log' 2>/dev/null
pkill -9 -f 'CAP_LOG.sh' 2>/dev/null
rm -f /tmp/midilink_a.fifo
echo "PC1 APAGADO"
