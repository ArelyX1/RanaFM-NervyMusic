# Variables de entorno `RANAFM_*` (red y ajustes)

**Uso:** define la configuración del puente. **Genera:** la CLI `rana`, el
maestro `midilink` y los scripts de `general/` leen estos valores en lugar de
IPs hardcodeadas.

## Cómo se cargan

Orden de precedencia (el primero que tenga valor gana):

1. Variables de entorno del shell (`RANAFM_...=valor rana status`).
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

## Prefijo antiguo `AR3LYXL_*` (alias)

El proyecto se renombró: el prefijo canónico es **`RANAFM_*`**, pero el
antiguo **`AR3LYXL_*` sigue funcionando** como alias en los tres puntos de
lectura (los `.env` viejos de PC1 y de cada follower no se rompen al
actualizar):

| Dónde | Cómo se aplica el alias |
|---|---|
| `rana` (Python) | `src/rana/shared/config.py` → `_migrate_legacy_env()`: copia `AR3LYXL_X` a `RANAFM_X` **solo si falta** la nueva |
| `midilink` (Rust) | `main()`: si falta `RANAFM_UDP_TARGETS`, copia `AR3LYXL_UDP_TARGETS` |
| scripts `general/*.sh` | `general/env.sh`: carga el `.env` y renombra `AR3LYXL_*` → `RANAFM_*` |

La precedencia no cambia (shell > `.env` > defectos): todo va por
`setdefault`, nunca pisa lo que ya venga definido.

Para dejar el `.env` limpio (opcional):

```bash
sed -i 's/AR3LYXL_/RANAFM_/g' .env
```

## Red (obligatorias)

| Variable | Ejemplo | Para qué |
|---|---|---|
| `RANAFM_PC1_HOST` | `192.168.100.14` | IP del PC1 (maestro). La usan `status` (ping), `doctor` y, si no hay `TEMPO_HOST`, `set-tempo`/`source` |
| `RANAFM_UDP_TARGETS` | `192.168.100.10:5006,192.168.100.11:5006` | **N followers**: lista `host:puerto` separada por coma. El maestro reenvía el MIDI crudo a **todos** |

Con `RANAFM_UDP_TARGETS` vacío no hay a dónde mandar: `rana services start
pc1` y `INICIAR_PC_A.sh` se niegan a arrancar (exit 2).

## Red (opcionales)

| Variable | Default | Para qué |
|---|---|---|
| `RANAFM_TEMPO_HOST` | vacío → `PC1_HOST` | a quién manda el BPM `set-tempo` y los comandos `source` (útil si el maestro cambia de IP) |
| `RANAFM_DEPLOY_HOSTS` | vacío → hosts de `UDP_TARGETS` | destinos de `rana deploy` / `DEPLOY_PC_B.sh` (uno por follower) |
| `RANAFM_TEMPO_PORT` | `9001` | puerto UDP de control (SETTEMPO + SOURCE) |
| `RANAFM_CTL_TIMEOUT` | `2.0` | segundos de espera de la respuesta de un comando |
| `RANAFM_RELAY_BIND` | `0.0.0.0` | dirección de escucha del relay |
| `RANAFM_RELAY_PORT` | `5006` | puerto UDP del relay (el mismo que en `UDP_TARGETS`) |
| `RANAFM_RELAY_MIDI_PORT` | `MIDILink input:Link` | puerto MIDI virtual de salida del relay |

## Rango de tempo

| Variable | Default |
|---|---|
| `RANAFM_TEMPO_MIN_BPM` | `10` |
| `RANAFM_TEMPO_MAX_BPM` | `500` |

## Rutas

| Variable | Default |
|---|---|
| `RANAFM_REPO_ROOT` | la raíz de este repo |
| `RANAFM_MIDILINK_BIN_PC1` | `pc1/midilink/target/release/midilink` |
| `RANAFM_MIDILINK_BIN_PC2` | `pc2/midilink` |
| `RANAFM_LOG_A` / `LOG_B` / `LOG_UDP` | `/tmp/midilink_{a,b}.log`, `/tmp/midilink_udp_recv.log` |
| `RANAFM_LOG_MAX_BYTES` | `5242880` (5 MB) |
| `RANAFM_MAPPING_INSTALLED` | `/usr/share/mixxx/controllers/Midi_for_light-scripts.js` |

## Deploy (credenciales)

| Variable | Default | Para qué |
|---|---|---|
| `RANAFM_DEPLOY_USER` | `arelyxl` | usuario ssh de los followers |
| `RANAFM_DEPLOY_PASSWORD` | vacío (**obligatoria para deploy**) | contraseña ssh (sshpass) |
| `RANAFM_DEPLOY_REMOTE_DIR` | `~/Downloads/Repos` | carpeta remota donde se copia el repo |

## Ejemplos

```bash
# ver qué está leyendo rana
rana doctor

# otro maestro puntual para un comando
RANAFM_TEMPO_HOST=192.168.100.42 rana set-tempo 130

# desplegar a un follower concreto
rana deploy --host 192.168.100.11
```
