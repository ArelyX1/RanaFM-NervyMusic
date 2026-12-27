# set-tempo — BPM manual

Escribe un BPM en la sesión Link del maestro sin necesidad de canción en Mixxx. Se propaga a los followers (y a Ableton) por Link.

## Uso

```bash
python/.venv/bin/rana set-tempo 194
python/.venv/bin/rana set-tempo 133.5 --host <otro_maestro> --port 9001
python/.venv/bin/rana tempo 194            # alias corto
python/.venv/bin/rana source bpm 194       # igual, con confirmación (ver source.md)

# script legado (mismo efecto)
bash general/SETTEMPO.sh 194 [host_pc1]
```

Funciona desde cualquier equipo (maestro o follower). Rango: **10–500 BPM**.

## Qué genera

- En PC1, línea en `/tmp/midilink_a.log`:
  `Setting BPM bpm="194" src="manual"`
- En el follower, el tempo de la sesión cambia → línea `Setting BPM` en `/tmp/midilink_b.log` y el MIDI Clock pasa a las 24 PPQN de ese BPM.
- BPM fuera de rango → `Error: BPM 999.0 fuera de rango (10-500)` y **exit 2** (no se envía nada).
