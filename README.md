# AR3LYXL — Bridge Mixxx → Ableton Link → MIDI

PC1 manda el tempo de Mixxx a PC2 por Ableton Link y UDP. PC2 sigue ese tempo y lo reparte a todos tus programas (synth, Strudel, PD, Carla, Chataigne) como MIDI Clock / Link — y ahora también **todo el MIDI crudo**: notes, CC, VU, MTC, play/stop.

## Qué hace hoy

Cosas funcionales que ya están implementadas y probadas:

- **Envía el BPM** de Mixxx a PC2 — exacto a 0.1 (sin límite de 177), por Ableton Link.
- **Envía MIDI Clock** de 24 PPQN a los programas de PC2 (`0xF8`), al tempo de la sesión.
- **Envía play/stop**: si suena algún deck → PC2 y Ableton reciben MIDI Start (`0xFA`); cuando se paran todos → Stop (`0xFC`). También al cerrar Mixxx.
- **Envía las notas** que produce Mixxx (deck activo) y **todo el MIDI crudo** (CC, pitch-bend, sysex…) de PC1 a PC2 por UDP.
- **Envía los VU**: niveles mono/izquierda/derecha como notas, cada 40 ms.
- **Envía MTC**: posición de la pista (timecode) por sysex.
- **Envía la posición de compás** (quantum 4) a los peers de Link — Ableton ve el beat real, no un reset.
- **Repite en la salida local** todo el MIDI que entra (menos las notas del protocolo, `0x30`–`0x38`), para conectar apps en el mismo PC.
- **Acepta BPM manual** por UDP (SETTEMPO) sin canción en Mixxx, desde PC1 o PC2.
- **Toggle de fuente (nuevo)**: `ar3lyxl source manual` desconecta a Mixxx y todo sale de llamadas manuales — o función por función (`source manual bpm,play`), con el resto siguiendo a Mixxx. Detalle: [docs/source.md](docs/source.md).
- **Emisión manual (nuevo)**: sin Mixxx se pueden mandar notas, CC, VU, MTC, play/stop, beats, deck y BPM desde la CLI o desde código (`ar3lyxl source note 69 100`); llegan al mismo sitio que las de Mixxx (salida local + apps de PC2).
- **Gestiona el sistema**: arrancar/apagar PC1 y PC2, logs con tope de 5 MB, deploy a PC2 y diagnóstico (`status` / `doctor`).

Detalle de cada mensaje: [docs/mensajes.md](docs/mensajes.md).

| | Host | IP LAN | Rol |
|---|---|---|---|
| PC1 (esta laptop) | `ady-serv` | `192.168.100.14` | **MAESTRO** (Mixxx) |
| PC2 | `adyx-srvpc` | `192.168.100.10` | **FOLLOWER** (synths) |

Usuario: `arelyxl` / contraseña: `elmomero123` (sudo incluido).

## Estructura
- `docs/` — un archivo por cosa: uso y qué genera ([índice](docs/README.md)).
- `src/ar3lyxl/` — paquete Python (CLI + capacidades: `source`, `relay`, `tempo`, `lifecycle`, `logs`, `deploy`, `diagnostics`).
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
# o: python/.venv/bin/ar3lyxl services start pc1   (CLI)
```
Abre Mixxx y pon un tema a sonar. Ver BPM: `bash general/VER_LOG_A.sh` → `Setting BPM bpm=... src=exact`.

**3. PC2 — copiar el repo y arrancar follower:**
```bash
bash general/DEPLOY_PC_B.sh          # desde PC1, copia AR3LYXL a PC2
# o: python/.venv/bin/ar3lyxl deploy
# En PC2:
bash ~/Downloads/Repos/AR3LYXL/general/INICIAR_PC_B.sh
# o: python/.venv/bin/ar3lyxl services start pc2
```
Ver BPM: `bash general/VER_LOG_B.sh`. Debe coincidir con PC1.

**4. BPM manual sin canción en Mixxx (desde cualquier PC):**
```bash
bash general/SETTEMPO.sh 194                    # script legado -> 192.168.100.14:9001
python/.venv/bin/ar3lyxl set-tempo 194          # CLI
```
Se propaga a PC2 por Link. Rango 10–500 BPM.

**5. Apagar:**
```bash
bash general/APAGAR_PC_B.sh   # en PC2   (o: ar3lyxl services stop pc2)
bash general/APAGAR_PC_A.sh   # en PC1   (o: ar3lyxl services stop pc1)
```

## CLI `ar3lyxl` (paquete en `src/`)

Arquitectura **hexagonal** (cada capacidad tiene sus puertos/adaptadores/servicio) + **screaming** (la estructura es el dominio: `relay`, `tempo`, `lifecycle`, `logs`, `deploy`, `diagnostics`). Typer + rich + pydantic-settings + structlog; todo es importable desde código (`from ar3lyxl.tempo import build_tempo_service`), la CLI es solo un adaptador más.

```bash
# instalar (una vez; ya hecho en este repo)
python3 -m venv python/.venv && python/.venv/bin/pip install -e .

python/.venv/bin/ar3lyxl --help
```

| Comando | Qué hace |
|---|---|
| `ar3lyxl relay` | Relay UDP→MIDI en vivo con panel de estado (`--port`, `--midi-out`, `--bind`) |
| `ar3lyxl set-tempo <bpm>` (alias `tempo`) | Escribe el BPM en la sesión Link del maestro |
| `ar3lyxl source ...` | **Toggle Mixxx ↔ manual** + emisión: `manual [lista]`, `mixxx`, `status`, `note`, `cc`, `vu`, `mtc`, `play`, `stop`, `beat`, `deck`, `bpm` ([guía](docs/source.md)) |
| `ar3lyxl services start\|stop pc1\|pc2` | Arranca/detiene midilink + relay + CAP_LOG (mismo flujo que `INICIAR_*`); en pc1 acepta `--source manual [--only bpm,play]` y `--debug` (logs de beat/note/cc/vu/mtc) |
| `ar3lyxl services status` | Procesos vivos por lado |
| `ar3lyxl logs [list\|show\|follow\|grep\|funcs\|clear\|rotate]` | Los tres logs de `/tmp` con tope de 5 MB; `show/follow` aceptan filtro por función (`logs show a bpm`) y `grep` busca en todos ([guía](docs/logs.md)) |
| `ar3lyxl deploy [--host]` | Copia el repo a PC2 + prepara el venv remoto (sshpass/scp) |
| `ar3lyxl status` | Procesos, puertos UDP, tamaño de logs y ping |
| `ar3lyxl doctor` | Diagnóstico con sugerencias (exit 1 si hay FAIL) |

Configuración por env con prefijo `AR3LYXL_` (p.ej. `AR3LYXL_PC2_HOST`, `AR3LYXL_RELAY_PORT`); ver `src/ar3lyxl/shared/config.py`.

## Qué viaja por el puente

La fuente de cada señal la decide el toggle (`ar3lyxl source ...`, ver
[docs/source.md](docs/source.md)): por defecto todo viene de Mixxx; en modo
manual la entrada de Mixxx se ignora y las señales las mandas tú.

- **Tempo/BPM**: `0x34` (≤177), `0x36`/`0x37` (BPM×10, res. 0.1) o intervalo entre beats con EMA → sesión Link.
- **Play/Stop (nuevo)**: el mapping emite la nota `0x38` cuando cualquier deck suena/se para → `set_is_playing` en Link con **start/stop sync** → PC2 y Ableton reciben `0xFA`/`0xFC`. Al cerrar Mixxx manda stop.
- **Reloj**: MIDI Clock 24 PPQN (`0xF8`) sincronizado al tempo Link + `0xFA`/`0xFC` de transporte.
- **Todo lo demás (nuevo)**: notes, CC, pitch-bend, VU (`0x40`–`0x6C`), MTC (sysex fullframe), etc. se **re-emiten** al puerto de salida local y llegan a PC2 por UDP → apps.
- **Notas reservadas del protocolo** (`0x30`, `0x32`, `0x34`, `0x36`, `0x37`, `0x38`): se consumen pero **no** se re-emiten (evita bucles y notas falsas en los synths).
- **Beat position (nuevo)**: contador de beats propio con **quantum 4**, así los peers Link ven posición real de compás (antes se forzaba beat 0 todo el tiempo).

## Detalles técnicos
- **Puertos**: UDP `5006` (MIDI crudo PC1→PC2), UDP `9001` (SETTEMPO→PC1), puertos ALSA virtuales `MIDILink input/output:Link`.
- **BPM exacto sin límite**: Mixxx envía `0x36`/`0x37` (BPM×10 en 2 bytes, resolución 0.1, hasta ~409 BPM). Fallback: `0x34` (≤177 BPM) o intervalo entre beats con EMA.
- **MIDI Clock**: generador interno de 24 PPQN (`0xFA`/`0xF8`/`0xFC`) en `MIDILink output:Link`, sincronizado al tempo Link; consulta Link a 100 Hz (no a 10 kHz) y emite `0xFA`/`0xFC` cuando cambia el transporte.
- **Logs**: los scripts de inicio muestran los logs **en vivo en la terminal** y además los guardan en `/tmp/midilink_a.log`, `/tmp/midilink_b.log`, `/tmp/midilink_udp_recv.log` (tmpfs = RAM: se truncan/rotan al iniciar y `CAP_LOG.sh` los limita a 5 MB en caliente). El log de BPM/beat solo es `INFO` cuando cambia el tempo (el resto es `DEBUG`); el relay imprime un resumen cada 10 s en vez de una línea por mensaje. **Cada línea lleva tag `funcion=`** (bpm, play, deck, beat, note, cc, vu, mtc...) y se puede filtrar: `ar3lyxl logs show a bpm` / `logs follow a deck` / `logs grep funcion=deck` / `logs funcs` (índice); los niveles `debug` se activan con `services start pc1 --debug`.
- **PC2 NO reenvía UDP** (`--follow`): evita el bucle `midilink → UDP → recv → midilink`.
- **Relay**: migrado al paquete (`src/ar3lyxl/relay/`); `pc2/recv_midi_udp.py` es un shim con la misma interfaz que sigue corriendo con la python3 de sistema (solo `mido`).
- **Recompilar** (si editas `pc1/midilink/src/*.rs`): `cd pc1/midilink && cargo build --release`, y copiar `target/release/midilink` a `pc2/midilink` + `DEPLOY_PC_B.sh`.

## Solución rápida
- **`ar3lyxl doctor`** primero: revisa venv, binarios, mapping, `/tmp`, red y herramientas con el arreglo sugerido.
- PC2 no sigue → verificar `ping 192.168.100.10`, que PC1 esté corriendo y que `aconnect -i` en PC2 muestre `MIDILink input` + `Link`.
- Mixxx no conecta → cerrar/abrir Mixxx o re-aplicar el preset `MIDI for light` sobre `Link` (el puerto de Rust debe existir ANTES de abrir Mixxx).
- Logs vacíos → mirar `/tmp/midilink_a.log` (PC1) o `/tmp/midilink_b.log` (PC2); el iniciador ya deja un `tail -f` en terminal.
