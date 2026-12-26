# Variables de entorno `AR3LYXL_*`

Todas son opcionales: los defaults ya apuntan a esta red. Se leen desde el entorno o desde un archivo `.env` en el directorio de trabajo. Definidas en `src/ar3lyxl/shared/config.py`.

## Red

| Variable | Default | Para qué |
|---|---|---|
| `AR3LYXL_PC1_HOST` | `192.168.100.14` | PC1 en `status`/`doctor` |
| `AR3LYXL_PC2_HOST` | `192.168.100.10` | PC2; destino por defecto de `deploy` |
| `AR3LYXL_TEMPO_HOST` | `192.168.100.14` | a quién manda el BPM `set-tempo` y los comandos `source` |
| `AR3LYXL_TEMPO_PORT` | `9001` | puerto UDP de control (SETTEMPO + SOURCE) |
| `AR3LYXL_CTL_TIMEOUT` | `2.0` | segundos de espera de respuesta de un comando de control |
| `AR3LYXL_UDP_TARGET_PC2` | `192.168.100.10:5006` | destino del MIDI crudo del maestro |
| `AR3LYXL_RELAY_BIND` | `0.0.0.0` | IP de escucha del relay |
| `AR3LYXL_RELAY_PORT` | `5006` | puerto UDP del relay |
| `AR3LYXL_RELAY_MIDI_PORT` | `MIDILink input:Link` | puerto MIDI de salida del relay |

## Rango de tempo

| Variable | Default |
|---|---|
| `AR3LYXL_TEMPO_MIN_BPM` | `10` |
| `AR3LYXL_TEMPO_MAX_BPM` | `500` |

## Rutas

| Variable | Default |
|---|---|
| `AR3LYXL_REPO_ROOT` | la raíz de este repo |
| `AR3LYXL_MIDILINK_BIN_PC1` | `pc1/midilink/target/release/midilink` |
| `AR3LYXL_MIDILINK_BIN_PC2` | `pc2/midilink` |
| `AR3LYXL_LOG_A` / `LOG_B` / `LOG_UDP` | `/tmp/midilink_{a,b}.log`, `/tmp/midilink_udp_recv.log` |
| `AR3LYXL_LOG_MAX_BYTES` | `5242880` (5 MB) |
| `AR3LYXL_MAPPING_INSTALLED` | `/usr/share/mixxx/controllers/Midi_for_light-scripts.js` |

## Deploy

| Variable | Default |
|---|---|
| `AR3LYXL_DEPLOY_USER` | `arelyxl` |
| `AR3LYXL_DEPLOY_PASSWORD` | `elmomero123` |
| `AR3LYXL_DEPLOY_REMOTE_DIR` | `~/Downloads/Repos` |

Ejemplo: `AR3LYXL_PC2_HOST=192.168.100.99 ar3lyxl status`.
