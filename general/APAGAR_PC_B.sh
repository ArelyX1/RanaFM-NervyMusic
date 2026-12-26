#!/bin/bash
# Detiene midilink --follow, recv_midi_udp y el visor de logs en PC2
pkill -9 -x midilink 2>/dev/null
pkill -9 -f 'recv_midi_udp.py' 2>/dev/null
pkill -9 -f 'tail -f /tmp/midilink_b.log' 2>/dev/null
pkill -9 -f 'CAP_LOG.sh' 2>/dev/null
rm -f /tmp/midilink_b.fifo /tmp/midilink_udp_recv.fifo
echo "PC2 APAGADO"
