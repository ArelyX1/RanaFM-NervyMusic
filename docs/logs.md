# Logs

Los tres logs viven en `/tmp` (tmpfs = RAM), por eso siempre llevan tope de **5 MB**.

| Nombre | Archivo | Quién lo escribe |
|---|---|---|
| `a` | `/tmp/midilink_a.log` | midilink maestro (PC1) |
| `b` | `/tmp/midilink_b.log` | midilink follower (PC2) |
| `udp` | `/tmp/midilink_udp_recv.log` | relay UDP→MIDI |

## Uso

```bash
python/.venv/bin/rana logs                 # inventario: tamaño y tope de cada uno
python/.venv/bin/rana logs show b -n 100   # últimas 100 líneas de "b"
python/.venv/bin/rana logs follow b        # seguir en vivo (Ctrl+C sale)
python/.venv/bin/rana logs clear           # vaciar todos (o: logs clear udp a)
python/.venv/bin/rana logs rotate          # rotar todos (o: logs rotate b)
```

### Log de cada función (filtro)

Cada línea de midilink lleva el tag `funcion=<nombre>`, y los comandos aceptan
un **filtro** (subcadena, sin distinguir mayúsculas: sirve `bpm`, `Setting BPM`
o `funcion=bpm`):

```bash
python/.venv/bin/rana logs funcs                    # índice de funciones
python/.venv/bin/rana logs show a bpm               # log de BPM
python/.venv/bin/rana logs show a deck              # log de deck
python/.venv/bin/rana logs show a play -n 100       # log de play/stop
python/.venv/bin/rana logs follow a beat            # beats en vivo
python/.venv/bin/rana logs grep funcion=deck        # buscar en todos los logs
python/.venv/bin/rana logs grep "Transport" udp     # texto libre, log concreto
```

| Función | Nivel | Qué loguea |
|---|---|---|
| `fuente` | info | cambios de fuente `mixxx` ↔ `manual` |
| `bpm` | info | `Setting BPM` (Mixxx, beats, manual, set-tempo) |
| `play` | info | transporte: play/stop y `MIDI Start/Stop` 0xFA/0xFC |
| `deck` | info | cambio de deck activo (nota 0x30) |
| `beat` | debug | beats: nota 0x32, `BEAT` manual y auto-beat |
| `note` | debug | notas musicales y note-off hacia el puente |
| `cc` | debug | control change |
| `vu` | debug | niveles VU (notas 0x40–0x6C) |
| `mtc` | debug | sysex MTC / timecode |
| `sysex` | debug | sysex que no es MTC |
| `poly` | debug | polypressure manual (`POLY`, 0xA0) |
| `pitch` | debug | pitch bend manual (`PITCH`, 0xE0) |
| `press` | debug | aftertouch de canal manual (`PRESS`, 0xD0) |
| `program` | debug | program change manual (`PROGRAM`, 0xC0) |
| `raw` | debug | bytes crudos inyectados (`RAW`) |

- **info** = siempre visible; **debug** = requiere arrancar con
  `rana services start pc1 --debug` (pone `RUST_LOG=midilink=debug`).
- El filtro de `show` busca hacia atrás (hasta 50 líneas por coincidencia) para
  devolver las últimas `--lines` coincidencias; `grep` recorre el archivo
  completo (hasta 500 hits por log); `follow` solo deja pasar lo que coincida.
- El log en `/tmp` queda **sin colores ANSI** (se pintan solo en terminal), así
  que `grep`/pipes externos también funcionan.

## Qué genera

- `logs` → tabla `Nombre | Archivo | Tamano | Tope` (en amarillo si pasó del 80 % del tope).
- `logs funcs` → tabla `Funcion | Nivel | Que loguea` + recordatorio del uso.
- `logs show` → las líneas del log; `sin coincidencias de 'bpm' en a` con el
  filtro; `vacío o inexistente` sin filtro y sin archivo.
- `logs follow` → líneas nuevas en vivo; si rota/truncan el archivo, sigue desde el principio.
- `logs grep` → `<log> | <línea>` por cada hit + `N coincidencia(s) de 'bpm'`;
  `sin coincidencias de 'zzz'` (exit 0); patrón vacío → exit 2.
- `logs clear` → `OK vaciados: udp` (archivo a 0 B).
- `logs rotate` → si el log pasó de 5 MB lo mueve a `<nombre>.1` y lo vacía: `OK rotados: a, b, udp`.

Mientras los servicios corren, `CAP_LOG.sh` hace ese mismo corte solo cada 60 s.
