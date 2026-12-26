# set-tempo — BPM manual

Escribe un BPM en la sesión Link del maestro sin necesidad de canción en Mixxx. Se propaga a PC2 (y a Ableton) por Link.

## Uso

```bash
python/.venv/bin/ar3lyxl set-tempo 194
python/.venv/bin/ar3lyxl set-tempo 133.5 --host 192.168.100.14 --port 9001
python/.venv/bin/ar3lyxl tempo 194            # alias corto
python/.venv/bin/ar3lyxl source bpm 194       # igual, con confirmación (ver source.md)

# script legado (mismo efecto)
bash general/SETTEMPO.sh 194 [host_pc1]
```

Funciona desde PC1 o PC2. Rango: **10–500 BPM**.

## Qué genera

- En PC1, línea en `/tmp/midilink_a.log`:
  `Setting BPM bpm="194" src="manual"`
- En PC2, el tempo de la sesión cambia → línea `Setting BPM` en `/tmp/midilink_b.log` y el MIDI Clock pasa a las 24 PPQN de ese BPM.
- BPM fuera de rango → `Error: BPM 999.0 fuera de rango (10-500)` y **exit 2** (no se envía nada).
