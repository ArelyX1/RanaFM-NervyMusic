# Fuente de señales — toggle Mixxx ↔ manual

Todo el puente puede venir de **Mixxx** (modo normal) o de **llamadas
manuales** (sin Mixxx). El toggle decide quién controla cada **función**, y
se puede elegir función por función: por ejemplo `bpm` y `play` en manual y
el resto siguiendo a Mixxx.

## El toggle

| Comando | Qué hace |
|---|---|
| `source mixxx` | Todo lo controla Mixxx (estado por defecto) |
| `source manual` | Todo manual: la entrada de Mixxx se ignora por completo |
| `source manual bpm,play` | Solo `bpm` y `play` manuales; el resto sigue viniendo de Mixxx |
| `source status` | Muestra la fuente actual |

**Sin lista = `all`** (todas las funciones en manual).

Funciones disponibles:

| Función | Qué controla |
|---|---|
| `bpm` | Tempo (Mixxx lo manda con 0x34/0x36/0x37) |
| `play` | Play/Stop (nota 0x38 → transporte Link) |
| `beat` | Posición de compás (0x32) |
| `note` | Notas musicales |
| `cc` | Control change |
| `vu` | Niveles VU (notas 0x40–0x6C) |
| `mtc` | Timecode (sysex MTC) |
| `deck` | Cambio de deck activo (0x30) |

### Uso (CLI)

```bash
python/.venv/bin/rana source status
python/.venv/bin/rana source manual              # todo manual (Mixxx off)
python/.venv/bin/rana source manual bpm,play     # lista parcial
python/.venv/bin/rana source mixxx               # volver a Mixxx

# opciones --host/--port van antes del subcomando:
python/.venv/bin/rana source --port 9011 status
```

### Uso (script legado, sin venv)

```bash
bash general/FUENTE.sh status            # o: FUENTE.sh manual [bpm,play] | mixxx
```

### Uso (API Python)

```python
from rana.source import build_source_service

svc = build_source_service()                  # maestro desde .env (AR3LYXL_PC1_HOST / TEMPO_HOST)
svc.state()                                   # -> SourceState(mode, funcs)
svc.set_manual()                              # todas las funciones
svc.set_manual("bpm,play")                    # lista parcial
svc.set_mixxx()                               # volver a Mixxx
```

## Comandos manuales (emisión sin Mixxx)

Con la fuente en `manual` (o con la función en la lista), estas señales se
injectan al mismo pipeline que las de Mixxx: salen por la **salida local**
de PC1 y viajan por **UDP a las apps de PC2**.

| Señal | CLI | API |
|---|---|---|
| Nota | `rana source note 69 100 [-c 0]` | `svc.note(69, 100)` |
| CC | `rana source cc 7 90` | `svc.cc(7, 90)` |
| VU | `rana source vu 64 100` | `svc.vu(64, 100)` |
| MTC | `rana source mtc 00:01:23:04` | `svc.mtc("00:01:23:04")` |
| Play/Stop | `rana source play` / `stop` | `svc.play()` / `svc.stop()` |
| Beat | `rana source beat` | `svc.beat()` |
| Deck | `rana source deck 0` | `svc.deck(0)` |
| BPM | `rana source bpm 128` | `svc.bpm(128)` |

- `note` con velocidad `0` = note-off. Canales: `-c 0-15` (default 0).
- `vu` solo acepta keys `0x40`–`0x6C` (64–108), como el mapping.
- `mtc` es fullframe de 25 fps (`hh:mm:ss:ff`, frames 0–29).
- `deck` manda `0x30` con dato `100 + deck` (igual que el mapping).
- `beat` avanza la posición de compás (quantum 4) **sin** tocar el tempo.
- `bpm` escribe en la sesión Link; funciona también en modo `mixxx`
  (es el mismo mecanismo que `set-tempo` / `SETTEMPO.sh`).
- Las notas reservadas del protocolo (`0x30`, `0x32`, `0x34`, `0x36`,
  `0x37`, `0x38`) no se pueden mandar con `note`: tienen su propio comando
  (`deck`, `beat`, `bpm`, `play`/`stop`).

## Auto-beat en modo manual

Si la función `beat` está en la lista manual y das `play`, midilink genera
los beats solo (al tempo de la sesión, quantum 4): Ableton y los peers de
Link ven el compás avanzar aunque no exista Mixxx.

## Qué genera

- **Respuesta a cada comando**: `OK ...` / `ERR ...` (la CLI sale con
  exit 1 si es `ERR` o si no hay respuesta en 2 s).
- **En `/tmp/midilink_a.log`** (INFO): `Fuente de senales fuente=manual bpm`
  en cada cambio; con `RUST_LOG=midilink=debug`: `Manual beat`,
  `Entrada ignorada (fuente manual)`.
- **En el puente**: las señales manuales aparecen en `MIDILink output:Link`
  (re-emisión local) y en el UDP 5006 hacia PC2 — igual que las de Mixxx.
- **Transporte**: `play`/`stop` → `0xFA`/`0xFC` en ambos PC por Link.

## Reglas del gate

| Estado | Entrada de Mixxx | Comandos manuales |
|---|---|---|
| `mixxx` | pasa todo | rechazados (`ERR fuente=mixxx...`), **excepto BPM** (legacy SETTEMPO) |
| `manual` (lista) | solo pasan las funciones **fuera** de la lista | solo las funciones **de** la lista |

- La lista se **reemplaza** en cada `source manual ...` (no se acumula).
- El toggle se resetea a `mixxx` al reiniciar el servicio; para arrancar en
  manual: `rana services start pc1 --source manual [--only bpm,play]`.

## Requisitos

- El maestro corriendo en PC1: `rana services start pc1`.
- Si no responde: `Error: sin respuesta de <maestro>:9001 (¿está
  corriendo el maestro? ...)`.
