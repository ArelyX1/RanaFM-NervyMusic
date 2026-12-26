# Relay UDP → MIDI (PC2)

Recibe datagramas UDP con MIDI crudo (los que manda el maestro por el 5006) y los escribe en un puerto MIDI virtual. Implementado en `src/ar3lyxl/relay/`.

## Uso

```bash
# CLI (con panel de estado en vivo; Ctrl+C para salir)
python/.venv/bin/ar3lyxl relay
python/.venv/bin/ar3lyxl relay --port 5006 --midi-out "MIDILink input:Link" --bind 0.0.0.0

# shim legado (python3 de sistema, sin venv; misma interfaz de siempre)
python3 pc2/recv_midi_udp.py 5006 "MIDILink input:Link"
```

Normalmente no se lanza a mano: lo arranca `ar3lyxl services start pc2`.

## Qué genera

- **Panel CLI** (o líneas en el log con el shim):
  - `[ok] total=N rate=X/s last=note_on from=192.168.100.14` — cada 10 s si hay tráfico.
  - `[idle] total=N sin datos hace Xs` — cada 30 s sin datos.
  - `ERR_PARSE len=…` — paquete que no es MIDI válido (máx. 1 cada 5 s).
- **MIDI en el puerto indicado**: cada datagrama válido → un mensaje MIDI (notes, CC, VU, MTC, clock…).
- **Log** `/tmp/midilink_udp_recv.log` cuando lo arranca `services start pc2`.
- Salidas de error: `ERR_BIND: <puerto ocupado>` / `ERR_OUT: <puerto MIDI no existe>` → exit 1.
