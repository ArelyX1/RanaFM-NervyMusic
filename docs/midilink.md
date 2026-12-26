# `midilink` — el binario Rust

Puente entre MIDI y Ableton Link. Dos modos: **maestro** (PC1, escucha Mixxx) y **follower** (PC2, sigue la sesión).

## Uso

```bash
# compilar (una vez o tras editar src/)
cd pc1/midilink && cargo build --release
cp target/release/midilink ../../pc2/midilink    # y/ar3lyxl deploy

# MAESTRO (PC1)
./pc1/midilink/target/release/midilink --udp-target 192.168.100.10:5006 --ctl-port 9001

# FOLLOWER (PC2)
./pc2/midilink --follow
```

Normalmente no se lanzan a mano: los arranca `ar3lyxl services start pc1|pc2`.

| Flag | Default | Qué hace |
|---|---|---|
| `-n, --name` | `Link` | nombre de los puertos ALSA virtuales |
| `--follow` | no | sigue tempo y transporte de la sesión Link (no setea tempo) |
| `--udp-target` | `192.168.100.10:5006` | a dónde reenvía el MIDI crudo (solo maestro) |
| `--ctl-port` | `9001` | puerto UDP de control (SETTEMPO + fuente); `0` lo desactiva |
| `--tempo` | — | BPM inicial manual |
| `--source` | `mixxx` | fuente inicial de las señales: `mixxx` \| `manual` |
| `--only` | (all) | funciones en modo manual, p.ej. `bpm,play` (requiere `--source manual`) |

### Puerto de control (UDP 9001, solo maestro)

Además del BPM, aquí vive el **toggle de fuente** y la **emisión manual**;
cada comando responde `OK ...`/`ERR ...` (salvo el número suelto de
SETTEMPO, que no responde, por compatibilidad con `nc -u`):

```
SOURCE mixxx | SOURCE manual [bpm,play...] | SOURCE?    toggle / consulta
BPM 128 · PLAY · STOP · BEAT · DECK 0                    transporte y tempo
NOTE 69 100 [canal] · CC 7 90 · VU 64 100 · MTC hh:mm:ss:ff
PING -> PONG
```

Detalle de funciones y reglas: [source.md](source.md).

## Qué genera

- **Puertos ALSA**: `MIDILink input:Link` (entra) y `MIDILink output:Link` (sale).
- **Maestro**: escribe tempo/beat/transporte en la sesión Link, manda el MIDI crudo por UDP `5006`, escucha el puerto de control (SETTEMPO/SOURCE) en UDP `9001`, aplica el **gate de fuente** (ignora la entrada de Mixxx en modo manual) y en la salida genera MIDI Clock 24 PPQN (`0xF8`) + `0xFA`/`0xFC` al cambiar el transporte; re-emite el MIDI de entrada excepto las notas reservadas (ver [mensajes.md](mensajes.md)).
- **Follower**: sigue el tempo/transporte Link → genera el mismo `0xF8`/`0xFA`/`0xFC` en su salida; el MIDI crudo le llega por el relay.
- **Auto-beat**: en modo manual con `beat` en la lista y transporte `play`, genera los beats solo (quantum 4) para que los peers de Link vean el compás.
- **Log**: stdout → `/tmp/midilink_a.log` (maestro) o `/tmp/midilink_b.log` (follower), con `RUST_LOG=midilink=info`. Líneas clave: `Setting BPM`, `Fuente de senales`, `Transport -> MIDI Start/Stop`, `Link updated peers=N`.
