# Funcionamiento interno

Cómo está construido el puente y qué ocurre con cada mensaje. Para usarlo,
no hace falta leer esto: ver [README](README.md). Para el detalle de cada
comando: [source.md](source.md), [midilink.md](midilink.md), [logs.md](logs.md).

## Vista general

```
 PC1 (maestro)                                   followers (N; p.ej. PC2)
┌─────────────────────────────┐                    ┌──────────────────────────┐
│ Mixxx                       │                    │ relay (Python)           │
│   │ puerto ALSA "Link"      │                    │   UDP :5006 ─► mido      │
│   ▼                         │   UDP crudo        │   ▼                      │
│ midilink (Rust)             │  RANAFM_UDP_      │ midilink --follow        │
│   gate de fuente            │  TARGETS ────────► │   (solo sigue Link:      │
│   │                         │  (N destinos)      │    tempo/transporte)     │
│   ├─► Ableton Link ─────────┼──► sesión ────────►│        │                 │
│   ├─► salida local (ALSA)   │                    │        ▼                 │
│   └─► puerto de control 9001│                    │ salida local (ALSA)      │
└─────────────────────────────┘                    └──────────────────────────┘
        ▲
        │ UDP texto (SOURCE, BPM, NOTE, RAW...)
   rana (CLI/Python) y tu código Python
```

Dos verdades que ordenan todo:

1. **El MIDI crudo viaja por UDP** (fan-out a N followers); **el tiempo y el
   transporte viajan por Ableton Link** (sesión compartida). No se duplica
   nada: cada canal lleva lo que le corresponde.
2. **El gate de fuente decide quién manda**, función por función, y vive en
   el maestro. Mixxx y tus llamadas manuales compiten por las mismas
   funciones; el toggle no es un interruptor global sino una **máscara**.

## `midilink` (Rust, `pc1/midilink/`)

Un solo binario con dos modos: **maestro** (por defecto) y **follower**
(`--follow`). Estructura interna:

| Módulo | Qué hace |
|---|---|
| `main.rs` | CLI (clap), puertos de control/reloj, `Pipeline` |
| `source.rs` | `Function`, `SourceGate` (máscara atómica), clasificación de mensajes |
| `adapter.rs` | Puente hacia Ableton Link: tempo, beats, transporte, VU/MTC |

### Hilos (maestro)

| Hilo | Frecuencia | Qué hace |
|---|---|---|
| Entrada MIDI | por mensaje | lee el puerto ALSA de entrada, aplica el gate y llama a `Pipeline::process` |
| Control UDP | por mensaje | escucha `:9001`, responde `OK`/`ERR` (o `None` en el SETTEMPO numérico legacy) |
| Reloj | **100 Hz** | consulta la sesión Link, manda `0xF8` (24 PPQN), `0xFA`/`xFC` y escribe el tempo si cambió |

El hilo de reloj consulta Link **100 veces por segundo** en vez de a la
frecuencia del pulso: es la misma precisión percibida con ~10.000 menos
capturas/commits por segundo (menos CPU y contención, importante en
sesiones de horas).

### Qué hace `Pipeline::process(stamp, raw)`

Para **cualquier** mensaje MIDI crudo, en este orden:

1. **UDP fan-out**: `send_to` a cada destino de `RANAFM_UDP_TARGETS`
   (N followers; solo en modo maestro). Si no hay destinos, no se reenvía.
2. **Adaptador Link**: `adapter.handle_raw_event` interpreta el mensaje —
   notas 0x30/0x32/0x34/0x36/0x37/0x38 son el *protocolo interno*
   (deck, beat, bpm, play), el resto son señales normales.
3. **Re-emisión local**: el mismo bytes se manda a `MIDILink output:Link`,
   **salvo** las notas reservadas del protocolo (para no crear bucles ni
   mandar notas falsas a los synths).

El gate entra antes, en `handle_input`: `classify(raw)` → función → si esa
fuente no la controla, el mensaje se descarta con
`Entrada ignorada (fuente manual)`.

### Gate de fuente

Nueve funciones, una por bit en un `AtomicU32` (lectura sin bloqueo desde
el hilo de entrada):

| Función | Clasificación del mensaje |
|---|---|
| `deck` | nota 0x30 |
| `beat` | nota 0x32 |
| `bpm` | notas 0x34 / 0x36 / 0x37, o `BPM` manual |
| `play` | nota 0x38 |
| `vu` | notas 0x40–0x6C |
| `note` | resto de notas (incluye note-off y polypressure) |
| `cc` | status 0xB0–0xBF |
| `mtc` | sysex que empieza `F0 7F 7F 01 01` (MTC fullframe) |
| `midi` | todo lo demás: 0xC0–0xDF, 0xE0–0xEF, sysex libre, bytes crudos |

`SOURCE mixxx` → todo lo controla Mixxx. `SOURCE manual [lista]` → solo
las de la lista; sin lista = `all`. Reglas completas en
[source.md](source.md).

### Relojes y tiempo

- **Timestamps**: µs desde el UNIX epoch (`SystemTime`), los mismos que usa
  Link, así los eventos de ambos orígenes se ordenan en la misma línea de
  tiempo.
- **Quantum 4**: el beat avanza de 4 en 4 (un compás), que es lo que
  Ableton Link publica a los peers.
- **MIDI Clock**: 24 PPQN (`0xF8`) generado por el hilo de reloj; el
  transporte se propaga con `0xFA` (start) / `0xFC` (stop) y con el flag
  `is_playing` de la sesión.
- **Modo follower**: no setea tempo (la sesión ya lo trae del maestro); el
  hilo de reloj solo observa y, si el tempo cambia >0.3 BPM, lo registra
  (`Setting BPM`) — es el rastro que deja un `rana tempo` en el log B.

## `rana` (Python, `src/rana/`)

### Arquitectura hexagonal

Cada caso de uso es un **slice vertical** con la misma forma:

```
src/rana/<caso>/
├── model.py      # dominio: entidades, enums, errores (sin I/O)
├── ports.py      # Protocol (interfaces) que el dominio necesita
├── adapters/     # implementación concreta del puerto (UDP, fs, ssh, mido...)
├── service.py    # lógica de uso: orquesta el modelo contra los puertos
├── wiring.py     # ensambla adaptadores + servicio (la única parte "sucia")
└── __init__.py   # expone build_<caso>_service(...) para usar desde fuera
```

| Slice | Caso de uso |
|---|---|
| `source` | toggle de fuente y emisión manual de MIDI |
| `tempo` | `set-tempo` (SETTEMPO legacy) |
| `relay` | UDP 5006 → mido (lo que corre en cada follower) |
| `logs` | mostrar/filtrar/rotar los logs de `/tmp` |
| `lifecycle` | arrancar/detener los servicios de cada PC |
| `diagnostics` | `status` y `doctor` (pings, chequeos) |
| `deploy` | copiar el repo a un follower e instalar el venv |
| `shared` | `Settings` (.env) y logging |
| `cli` | capa fina typer+rich: traduce argv a llamadas de servicio |

**Regla**: `model.py` y `service.py` no importan typer, rich ni sockets;
solo `wiring.py` conoce la implementación concreta. Por eso el mismo
código sirve desde la terminal y desde un script tuyo.

### Usarlo desde tu código

```python
from rana.source import build_source_service      # emisión + toggle
from rana.tempo import build_tempo_service        # set-tempo
from rana.relay import build_relay                # UDP -> mido
from rana.logs import build_log_service           # leer los logs

svc = build_source_service()      # lee .env / RANAFM_* (o --host/--port)
svc.set_manual("bpm,note")
svc.note(69, 100)
svc.pitch_bend(8191)
```

Las fábricas `build_*` resuelven la configuración y arman el adaptador;
todo lo demás es dominio puro. Un `ConfigError` (falta `.env`) se
convierte en `Config: ...` con exit 2 solo en la CLI (`rana.cli.main:run`),
así en tus scripts puedes capturarlo como excepción.

### Configuración (sin IPs en el código)

`shared/config.py` define `Settings` (pydantic-settings, prefijo
`RANAFM_`, lee el `.env` de la raíz del repo). Precedencia:

```
variable de entorno del shell  >  .env  >  default (sin IPs)
```

Los valores de red no tienen default: si faltan, `require_*` lanza
`ConfigError` con la pista `cp .env.example .env`. Ver
[variables.md](variables.md).

## Red y protocolos

| UDP | Puerto | Quién | Contenido |
|---|---|---|---|
| Control | `9001` | solo maestro | texto: `SOURCE`, `BPM`, `NOTE`, `RAW`... → `OK`/`ERR` |
| Relay | `5006` | maestro → followers | **MIDI crudo en binario** (fan-out a N) |

- **Legacy**: un número suelto (`SETTEMPO.sh`) cambia el tempo y **no
  responde**; todo lo demás sí contesta en la misma ida/vuelta (2 s de
  timeout en la CLI).
- El texto es UTF-8 de una línea; los hex (`SYSEX`, `RAW`) aceptan
  separadores opcionales y hasta 240 bytes.

## Logs y RAM (corridas de horas)

- Todo el logging vive en `/tmp` = **tmpfs** (RAM, no disco), y cada archivo
  está limitado a **5 MB**: `CAP_LOG.sh` recorta cada 60 s mientras los
  servicios corren, `rana logs rotate` a mano.
- `midilink` hace `info` cuando **algo cambia** (tempo, transporte, deck,
  fuente) y también en cada señal (note, cc, vu, mtc…), con **tope de 1 línea
  por segundo y tag** para que `/tmp` no crezca; `--debug`
  (`services start pc1 --debug` → `RUST_LOG=midilink=debug`) añade el detalle
  que se queda fuera del tope. Los comandos manuales del puerto de control se
  loguean siempre, sin tope.
- El relay imprime un resumen cada 10 s en vez de una línea por mensaje, con el
  tag `funcion=` del último mensaje recibido.
- **Cada línea lleva `funcion=<tag>`** para filtrar, y cada función es un flag
  en `show`/`follow`/`grep`: `rana logs show a --bpm`, `logs follow --note`,
  `logs grep funcion=note`, índice en `logs funcs`.

Detalle en [logs.md](logs.md).

## Ciclo de vida

```
rana services start pc1|pc2   →  lanza binario + relay (y CAP_LOG), log en /tmp
rana status                   →  pings a PC1 y a cada follower + procesos
rana doctor                   →  chequeos profundos (sshpass, venv, .env, targets)
rana services stop pc1|pc2    →  mata los procesos de ese lado
```

Los scripts legados (`general/INICIAR_*.sh`, `SETTEMPO.sh`, `FUENTE.sh`)
son envoltorios que cargan `.env` y llaman a lo mismo; equivalencia en
[scripts-legados.md](scripts-legados.md).

## Pruebas

No hay pytest: cada archivo es un script suelto que sale con exit 1 si algo
falla (usa los logs de prueba `/tmp/rana_test_*.log`, no toca los reales).

```bash
python/.venv/bin/python tests/test_logs_flags.py   # filtros y flags --funcion en show/follow/grep
python/.venv/bin/python tests/test_e2e_info.py     # binario real: CTL, bytes UDP, niveles y tope de log
```

## Mapa de archivos

```
AR3LYXL/
├── .env.example        # plantilla de configuración (commiteada)
├── .env                # tu config real (ignorado por git)
├── src/rana/           # paquete Python (ver arriba)
├── tests/              # regresión (scripts sueltos, ver arriba)
├── pc1/midilink/       # binario Rust (maestro + follower)
├── pc2/midilink        # binario compilado para los followers
├── pc2/recv_midi_udp.py# shim del relay (delega en rana.relay)
├── general/            # scripts legados + CAP_LOG.sh
├── docs/               # un archivo por cosa (este índice: docs/README.md)
└── python/.venv/       # entorno con la CLI `rana`
```
