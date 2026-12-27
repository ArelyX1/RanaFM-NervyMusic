# `midilink` — el binario Rust

Puente entre MIDI y Ableton Link. Dos modos: **maestro** (PC1, escucha Mixxx) y **follower** (cada follower, sigue la sesión).

## Uso

```bash
# compilar (una vez o tras editar src/)
cd pc1/midilink && cargo build --release
cp target/release/midilink ../../pc2/midilink    # y/rana deploy

# MAESTRO (PC1) — los destinos salen de .env (RANAFM_UDP_TARGETS)
./pc1/midilink/target/release/midilink --ctl-port 9001
# ...o indicándolos a mano (lista separada por coma = N followers)
./pc1/midilink/target/release/midilink --udp-target follower1:5006,follower2:5006

# FOLLOWER
./pc2/midilink --follow
```

Normalmente no se lanzan a mano: los arranca `rana services start pc1|pc2`.

| Flag | Default | Qué hace |
|---|---|---|
| `-n, --name` | `Link` | nombre de los puertos ALSA virtuales |
| `--follow` | no | sigue tempo y transporte de la sesión Link (no setea tempo) |
| `--udp-target` | `RANAFM_UDP_TARGETS` (`.env`) | a dónde reenvía el MIDI crudo: lista `host:puerto` separada por coma (N followers; solo maestro) |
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
NOTE 69 100 [canal] · NOTEOFF 69 [vel] · CC 7 90 · VU 64 100
POLY 69 50 · PITCH <-8192..8191> · PRESS 90 · PROGRAM 42
MTC hh:mm:ss:ff · SYSEX <hex> · RAW <hex>                todo el MIDI
PING -> PONG
```

Detalle de funciones y reglas: [source.md](source.md).

## Qué genera

- **Puertos ALSA**: `MIDILink input:Link` (entra) y `MIDILink output:Link` (sale).
- **Maestro**: escribe tempo/beat/transporte en la sesión Link, manda el MIDI crudo por UDP a **todos** los destinos de `RANAFM_UDP_TARGETS` (`:5006` por defecto), escucha el puerto de control (SETTEMPO/SOURCE) en UDP `9001`, aplica el **gate de fuente** (ignora la entrada de Mixxx en modo manual) y en la salida genera MIDI Clock 24 PPQN (`0xF8`) + `0xFA`/`0xFC` al cambiar el transporte; re-emite el MIDI de entrada excepto las notas reservadas (ver [mensajes.md](mensajes.md)). Sin destinos configurados avisa `Sin destinos UDP` y no reenvía nada.
- **Follower**: sigue el tempo/transporte Link → genera el mismo `0xF8`/`0xFA`/`0xFC` en su salida; el MIDI crudo le llega por el relay.
- **Auto-beat**: en modo manual con `beat` en la lista y transporte `play`, genera los beats solo (quantum 4) para que los peers de Link vean el compás.
- **Log**: stdout → `/tmp/midilink_a.log` (maestro) o `/tmp/midilink_b.log` (follower), con `RUST_LOG=midilink=info`. Líneas clave: `Setting BPM`, `Fuente de senales`, `Transport -> MIDI Start/Stop`, `Link updated peers=N`.
