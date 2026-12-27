# RanaFM-NervyMusic — Bridge Mixxx → Ableton Link → MIDI

> Repo: **https://github.com/ArelyX1/RanaFM-NervyMusic** (antes `AR3LYXl-soft`).
> Variables de entorno con prefijo **`RANAFM_*`** (el antiguo `AR3LYXL_*` se
> acepta como alias). La carpeta local y los nombres de máquina (`PC1`,
> `adyx-srvpc`) no cambian.

PC1 (maestro) manda el tempo de Mixxx a tus **followers** (N máquinas) por Ableton Link y UDP. Cada follower sigue ese tempo y lo reparte a todos tus programas (synth, Strudel, PD, Carla, Chataigne) como MIDI Clock / Link — y ahora también **todo el MIDI crudo**: notes, CC, VU, MTC, play/stop.

## Qué hace hoy

Cosas funcionales que ya están implementadas y probadas:

- **Envía el BPM** de Mixxx a los followers — exacto a 0.1 (sin límite de 177), por Ableton Link.
- **Envía MIDI Clock** de 24 PPQN a los programas de cada follower (`0xF8`), al tempo de la sesión.
- **Envía play/stop**: si suena algún deck → el follower y Ableton reciben MIDI Start (`0xFA`); cuando se paran todos → Stop (`0xFC`). También al cerrar Mixxx.
- **Envía las notas** que produce Mixxx (deck activo) y **todo el MIDI crudo** (CC, pitch-bend, sysex…) de PC1 al follower por UDP.
- **Envía los VU**: niveles mono/izquierda/derecha como notas, cada 40 ms.
- **Envía MTC**: posición de la pista (timecode) por sysex.
- **Envía la posición de compás** (quantum 4) a los peers de Link — Ableton ve el beat real, no un reset.
- **Repite en la salida local** todo el MIDI que entra (menos las notas del protocolo, `0x30`–`0x38`), para conectar apps en el mismo PC.
- **Acepta BPM manual** por UDP (SETTEMPO) sin canción en Mixxx, desde cualquier equipo de la LAN (maestro o follower).
- **Toggle de fuente (nuevo)**: `rana source manual` desconecta a Mixxx y todo sale de llamadas manuales — o función por función (`source manual bpm,play`), con el resto siguiendo a Mixxx. Detalle: [docs/source.md](docs/source.md).
- **Emisión manual (nuevo)**: sin Mixxx se puede mandar **todo el MIDI** — notas, note-off, polypressure, pitch bend, aftertouch, program change, CC, VU, MTC, sysex libre, bytes crudos, play/stop, beats, deck y BPM — desde la CLI o desde código Python (`rana source note 69 100`, `rana source pitch 8191`, `rana source raw "90 3C 64"`); llega al mismo sitio que las de Mixxx (salida local + apps del follower). Detalle: [docs/source.md](docs/source.md).
- **Gestiona el sistema**: arrancar/apagar el maestro (`pc1`) y cada follower (`pc2`), logs con tope de 5 MB, deploy a los followers y diagnóstico (`status` / `doctor`).

Detalle de cada mensaje: [docs/mensajes.md](docs/mensajes.md).

La red **no está hardcodeada**: hosts y followers viven en **`.env`**
(`cp .env.example .env` la primera vez; ver [docs/variables.md](docs/variables.md)).

| | Host | IP LAN (en `.env`) | Rol |
|---|---|---|---|
| PC1 (esta laptop) | `ady-serv` | `RANAFM_PC1_HOST` | **MAESTRO** (Mixxx) |
| followers (N) | `adyx-srvpc`, … | `RANAFM_UDP_TARGETS` | **FOLLOWERS** (synths), N máquinas |

Credenciales de deploy (sshpass): `RANAFM_DEPLOY_USER` / `RANAFM_DEPLOY_PASSWORD` en `.env`.

## Estructura
- `docs/` — un archivo por cosa: uso y qué genera ([índice](docs/README.md)).
- `docs/interno.md` — cómo funciona por dentro (hilos, gate, protocolos, arquitectura hexagonal).
- `src/rana/` — paquete Python (CLI + capacidades: `source`, `relay`, `tempo`, `lifecycle`, `logs`, `deploy`, `diagnostics`).
- `pc1/` — fuente Rust `midilink/` (con binario compilado) + `Midi_for_light-scripts.js` (mapping Mixxx parcheada).
- `pc2/` — binario `midilink` (`--follow`), `recv_midi_udp.py` (shim de compatibilidad del relay), `chataigne_module/`.
- `general/` — scripts de arranque, apagado, SETTEMPO, logs, instalación y deploy (siguen funcionando igual).
- `pyproject.toml` + `python/.venv/` — el paquete y su entorno.

## Ejecución (en orden)

**1. PC1 — instalar mapping de Mixxx (una sola vez):**
```bash
bash general/INSTALAR_MIXXX_PC1.sh
```
Luego en Mixxx: *Preferencias → Controladores → dispositivo Link → "MIDI for light" → Aplicar* (o reiniciar Mixxx).

**2. PC1 — arrancar maestro:**
```bash
bash general/INICIAR_PC_A.sh          # script legado
# o: python/.venv/bin/rana services start pc1   (CLI)
```
Abre Mixxx y pon un tema a sonar. Ver BPM: `bash general/VER_LOG_A.sh` → `Setting BPM bpm=... src=exact`.

**3. Follower — copiar el repo y arrancar (uno por follower):**
```bash
bash general/DEPLOY_PC_B.sh          # desde PC1, copia el repo al follower
# o: python/.venv/bin/rana deploy
# En el follower:
bash ~/Downloads/Repos/AR3LYXL/general/INICIAR_PC_B.sh
# o: python/.venv/bin/rana services start pc2
```
Ver BPM: `bash general/VER_LOG_B.sh`. Debe coincidir con PC1.

**4. BPM manual sin canción en Mixxx (desde cualquier PC):**
```bash
bash general/SETTEMPO.sh 194                    # script legado -> maestro:9001 (RANAFM_PC1_HOST)
python/.venv/bin/rana set-tempo 194          # CLI
```
Se propaga a los followers por Link. Rango 10–500 BPM.

**5. Apagar:**
```bash
bash general/APAGAR_PC_B.sh   # en el follower   (o: rana services stop follower)
bash general/APAGAR_PC_A.sh   # en PC1   (o: rana services stop pc1)
```

## CLI `rana` (paquete en `src/`)

Arquitectura **hexagonal** (cada capacidad tiene sus puertos/adaptadores/servicio) + **screaming** (la estructura es el dominio: `relay`, `tempo`, `lifecycle`, `logs`, `deploy`, `diagnostics`). Typer + rich + pydantic-settings + structlog; todo es importable desde código (`from rana.tempo import build_tempo_service`), la CLI es solo un adaptador más.

```bash
# instalar (una vez; ya hecho en este repo)
python3 -m venv python/.venv && python/.venv/bin/pip install -e .

python/.venv/bin/rana --help
```

| Comando | Qué hace |
|---|---|
| `rana relay` | Relay UDP→MIDI en vivo con panel de estado (`--port`, `--midi-out`, `--bind`) |
| `rana set-tempo <bpm>` (alias `tempo`) | Escribe el BPM en la sesión Link del maestro |
| `rana source ...` | **Toggle Mixxx ↔ manual** + emisión: `manual [lista]`, `mixxx`, `status`, `note`, `cc`, `vu`, `mtc`, `play`, `stop`, `beat`, `deck`, `bpm` ([guía](docs/source.md)) |
| `rana services start\|stop pc1\|pc2` | Arranca/detiene midilink + relay + CAP_LOG (mismo flujo que `INICIAR_*`); en pc1 acepta `--source manual [--only bpm,play]` y `--debug` (detalle extra de beat/note/cc/vu/mtc) |
| `rana services status` | Procesos vivos por lado |
| `rana logs [list\|show\|follow\|grep\|funcs\|clear\|rotate]` | Los tres logs de `/tmp` con tope de 5 MB; `show/follow/grep` aceptan **flag por función** (`logs show a --bpm`, `logs follow --note`, `logs grep --cc`) además de texto libre (`logs show a bpm`) ([guía](docs/logs.md)) |
| `rana deploy [--host]` | Copia el repo a un follower (host de `.env` o `--host`) + prepara el venv remoto (sshpass/scp) |
| `rana status` | Procesos, puertos UDP, tamaño de logs y ping |
| `rana doctor` | Diagnóstico con sugerencias (exit 1 si hay FAIL) |

Configuración por env con prefijo `RANAFM_` desde **`.env`** (p.ej.
`RANAFM_PC1_HOST`, `RANAFM_UDP_TARGETS` = lista `host:puerto` con **N
followers**, `RANAFM_RELAY_PORT`); sin IPs en el código. Si falta algo, los
comandos imprimen `Config: …` y salen con exit 2. Referencia:
[docs/variables.md](docs/variables.md) y `src/rana/shared/config.py`.

## Qué viaja por el puente

La fuente de cada señal la decide el toggle (`rana source ...`, ver
[docs/source.md](docs/source.md)): por defecto todo viene de Mixxx; en modo
manual la entrada de Mixxx se ignora y las señales las mandas tú.

- **Tempo/BPM**: `0x34` (≤177), `0x36`/`0x37` (BPM×10, res. 0.1) o intervalo entre beats con EMA → sesión Link.
- **Play/Stop (nuevo)**: el mapping emite la nota `0x38` cuando cualquier deck suena/se para → `set_is_playing` en Link con **start/stop sync** → el follower y Ableton reciben `0xFA`/`0xFC`. Al cerrar Mixxx manda stop.
- **Reloj**: MIDI Clock 24 PPQN (`0xF8`) sincronizado al tempo Link + `0xFA`/`0xFC` de transporte.
- **Todo lo demás (nuevo)**: notes, CC, pitch-bend, VU (`0x40`–`0x6C`), MTC (sysex fullframe), etc. se **re-emiten** al puerto de salida local y llegan al follower por UDP → apps.
- **Notas reservadas del protocolo** (`0x30`, `0x32`, `0x34`, `0x36`, `0x37`, `0x38`): se consumen pero **no** se re-emiten (evita bucles y notas falsas en los synths).
- **Beat position (nuevo)**: contador de beats propio con **quantum 4**, así los peers Link ven posición real de compás (antes se forzaba beat 0 todo el tiempo).

## Detalles técnicos
- **Puertos**: UDP `5006` (MIDI crudo maestro→followers), UDP `9001` (SETTEMPO→maestro), puertos ALSA virtuales `MIDILink input/output:Link`.
- **BPM exacto sin límite**: Mixxx envía `0x36`/`0x37` (BPM×10 en 2 bytes, resolución 0.1, hasta ~409 BPM). Fallback: `0x34` (≤177 BPM) o intervalo entre beats con EMA.
- **MIDI Clock**: generador interno de 24 PPQN (`0xFA`/`0xF8`/`0xFC`) en `MIDILink output:Link`, sincronizado al tempo Link; consulta Link a 100 Hz (no a 10 kHz) y emite `0xFA`/`0xFC` cuando cambia el transporte.
- **Logs**: los scripts de inicio muestran los logs **en vivo en la terminal** y además los guardan en `/tmp/midilink_a.log`, `/tmp/midilink_b.log`, `/tmp/midilink_udp_recv.log` (tmpfs = RAM: se truncan/rotan al iniciar y `CAP_LOG.sh` los limita a 5 MB en caliente). **Cada equipo solo ve los suyos**: `a` en el maestro, `b` y `udp` en cada follower. Las señales (note, cc, vu, mtc, beat…) se loguean a nivel `INFO` con **tope de 1 línea por segundo y tag**, y el relay imprime un resumen cada 10 s con su tag `funcion=`. **Cada línea lleva tag `funcion=`** (fuente, bpm, play, deck, beat, note, cc, vu, mtc…) y cada función es un **flag** en `show`/`follow`/`grep`: `rana logs show a --bpm` / `logs follow --note` / `logs grep --cc` / `logs funcs` (índice); también vale texto libre (`logs show a bpm`) y `services start pc1 --debug` añade el detalle fuera del tope ([guía](docs/logs.md) con los comandos por PC).
- **El follower NO reenvía UDP** (`--follow`): evita el bucle `midilink → UDP → recv → midilink`.
- **Relay**: migrado al paquete (`src/rana/relay/`); `pc2/recv_midi_udp.py` es un shim con la misma interfaz que sigue corriendo con la python3 de sistema (solo `mido`).
- **Recompilar** (si editas `pc1/midilink/src/*.rs`): `cd pc1/midilink && cargo build --release`, y copiar `target/release/midilink` a `pc2/midilink` **antes** de `DEPLOY_PC_B.sh` / `rana deploy` (el deploy solo copia, no compila; ver [docs/deploy.md](docs/deploy.md)).

## Solución rápida
- **`rana doctor`** primero: revisa venv, binarios, mapping, `/tmp`, red y herramientas con el arreglo sugerido.
- Un follower no sigue → verificar el `ping` de `rana status` (PC1 y cada follower), que PC1 esté corriendo y que `aconnect -i` en ese follower muestre `MIDILink input` + `Link`.
- Mixxx no conecta → cerrar/abrir Mixxx o re-aplicar el preset `MIDI for light` sobre `Link` (el puerto de Rust debe existir ANTES de abrir Mixxx).
- Logs vacíos → mirar `/tmp/midilink_a.log` (PC1) o `/tmp/midilink_b.log` (follower); el iniciador ya deja un `tail -f` en terminal.
