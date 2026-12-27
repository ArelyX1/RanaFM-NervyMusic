# Servicios — arrancar y detener

Arranca/detiene todos los procesos de un lado (maestro o follower) con el mismo flujo que los scripts `INICIAR_*`/`APAGAR_*`.

## Uso

```bash
python/.venv/bin/rana services start pc1     # en PC1
python/.venv/bin/rana services start pc2     # en el follower
python/.venv/bin/rana services status        # qué hay corriendo
python/.venv/bin/rana services stop pc1      # apaga ese lado
python/.venv/bin/rana services stop pc2

# fuente de las señales al arrancar (solo pc1; ver docs/source.md):
python/.venv/bin/rana services start pc1 --source manual
python/.venv/bin/rana services start pc1 --source manual --only bpm,play

# logs en nivel debug: beat, note, cc, vu, mtc (ver docs/logs.md):
python/.venv/bin/rana services start pc1 --debug
```

## Qué genera

**`services start pc1`**
1. Mata restos (`midilink`, visores, `CAP_LOG.sh`), rota `/tmp/midilink_a.log` si pasó de 5 MB y lo vacía.
2. Proceso `midilink` (maestro) con `--udp-target <lista de RANAFM_UDP_TARGETS> --ctl-port 9001` (+ `--source`/`--only` si se pasaron), `RUST_LOG=midilink=info` (o `midilink=debug` con `--debug`, que añade el detalle de beat/note/cc/vu/mtc fuera del tope de 1/s), saliendo al log `a`.
3. Proceso `CAP_LOG.sh` que trunca ese log a 5 MB cada 60 s.
- Resultado: `OK pc1 iniciado` + pids + `fuente=manual funciones=bpm` (si se indicó). Puerto `:9001` (control) escuchando.

Errores: `Fuente invalida: raro (mixxx|manual)`, `--only requiere --source manual`, `--source/--only solo aplican a pc1`, y `Config: Sin followers: define RANAFM_UDP_TARGETS …` (exit 2) si `.env` no tiene destinos.

**`services start pc2`**
1. Mata restos, rota `/tmp/midilink_b.log` y `/tmp/midilink_udp_recv.log`.
2. `midilink --follow` → log `b`.
3. Relay (`recv_midi_udp.py` 5006 → `MIDILink input:Link`) → log `udp`.
4. `CAP_LOG.sh` sobre los dos logs.
- Resultado: `OK pc2 iniciado` + pids. Log udp: `LISTENING UDP :5006 -> MIDILink input:Link`.

**`services status`** → tabla lado/servicio con `activo (pid …)` o `detenido` (distingue maestro de follower por `--follow`).

**`services stop`** → `OK pc1 detenido (N proceso(s) kill)`.

Notas:
- `start` tarda ~5 s a propósito (espera a que existan los puertos ALSA antes del relay).
- Si falta el binario: `Error: Binario no encontrado …` → exit 1.
