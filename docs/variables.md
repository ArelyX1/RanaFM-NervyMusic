# Variables de entorno `AR3LYXL_*` (red y ajustes)

**Uso:** define la configuración del puente. **Genera:** la CLI `rana`, el
maestro `midilink` y los scripts de `general/` leen estos valores en lugar de
IPs hardcodeadas.

## Cómo se cargan

Orden de precedencia (el primero que tenga valor gana):

1. Variables de entorno del shell (`AR3LYXL_...=valor rana status`).
2. Archivo **`.env`** en la raíz del repo (lo leen `rana` con
   pydantic-settings, `midilink` con dotenvy y los scripts con `set -a`).
3. Valor por defecto de `src/rana/shared/config.py` (solo rutas, puertos y
   timeouts: **nunca IPs**).

Primera vez:

```bash
cp .env.example .env   # y editar tus hosts
```

`.env` está en `.gitignore`: no se commitea (guarda IPs y credenciales).
Si falta algo, los comandos avisan con `Config: ...` y **exit 2** (nada de
tracebacks).

## Red (obligatorias)

| Variable | Ejemplo | Para qué |
|---|---|---|
| `AR3LYXL_PC1_HOST` | `192.168.100.14` | IP del PC1 (maestro). La usan `status` (ping), `doctor` y, si no hay `TEMPO_HOST`, `set-tempo`/`source` |
| `AR3LYXL_UDP_TARGETS` | `192.168.100.10:5006,192.168.100.11:5006` | **N followers**: lista `host:puerto` separada por coma. El maestro reenvía el MIDI crudo a **todos** |

Con `AR3LYXL_UDP_TARGETS` vacío no hay a dónde mandar: `rana services start
pc1` y `INICIAR_PC_A.sh` se niegan a arrancar (exit 2).

## Red (opcionales)

| Variable | Default | Para qué |
|---|---|---|
| `AR3LYXL_TEMPO_HOST` | vacío → `PC1_HOST` | a quién manda el BPM `set-tempo` y los comandos `source` (útil si el maestro cambia de IP) |
| `AR3LYXL_DEPLOY_HOSTS` | vacío → hosts de `UDP_TARGETS` | destinos de `rana deploy` / `DEPLOY_PC_B.sh` (uno por follower) |
| `AR3LYXL_TEMPO_PORT` | `9001` | puerto UDP de control (SETTEMPO + SOURCE) |
| `AR3LYXL_CTL_TIMEOUT` | `2.0` | segundos de espera de la respuesta de un comando |
| `AR3LYXL_RELAY_BIND` | `0.0.0.0` | dirección de escucha del relay |
| `AR3LYXL_RELAY_PORT` | `5006` | puerto UDP del relay (el mismo que en `UDP_TARGETS`) |
| `AR3LYXL_RELAY_MIDI_PORT` | `MIDILink input:Link` | puerto MIDI virtual de salida del relay |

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

## Deploy (credenciales)

| Variable | Default | Para qué |
|---|---|---|
| `AR3LYXL_DEPLOY_USER` | `arelyxl` | usuario ssh de los followers |
| `AR3LYXL_DEPLOY_PASSWORD` | vacío (**obligatoria para deploy**) | contraseña ssh (sshpass) |
| `AR3LYXL_DEPLOY_REMOTE_DIR` | `~/Downloads/Repos` | carpeta remota donde se copia el repo |

## Ejemplos

```bash
# ver qué está leyendo rana
rana doctor

# otro maestro puntual para un comando
AR3LYXL_TEMPO_HOST=192.168.100.42 rana set-tempo 130

# desplegar a un follower concreto
rana deploy --host 192.168.100.11
```
