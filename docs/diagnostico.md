# Diagnóstico — `status` y `doctor`

## Uso

```bash
python/.venv/bin/ar3lyxl status    # instantánea
python/.venv/bin/ar3lyxl doctor    # chequeos con arreglo sugerido
```

## Qué genera

**`status`** → tabla con cuatro filas:
- `procesos` — los vivos de este PC (midilink, relay, CAP_LOG, Mixxx, visores).
- `udp listen` — solo los puertos del proyecto si escuchan: `:5006` (relay) y `:9001` (SETTEMPO).
- `logs /tmp` — tamaño de `a`, `b`, `udp`.
- `ping` — `192.168.100.14` y `192.168.100.10` con ok / sin respuesta.

**`doctor`** → tabla de chequeos con nivel `OK / WARN / FAIL / INFO` y, si algo falla, la columna **Arreglo** con el comando exacto. Revisa:

| Check | Si falla sugiere |
|---|---|
| python / venv CLI | `pip install -e .` |
| midilink PC1 / PC2 | `cargo build --release` / `ar3lyxl deploy` |
| mapping Mixxx | `bash general/INSTALAR_MIXXX_PC1.sh` |
| /tmp tmpfs sin CAP_LOG | `ar3lyxl services start pc1\|pc2` |
| logs cerca del tope | `ar3lyxl logs rotate` |
| ping PC1 / PC2 | revisar la LAN |
| sshpass | `sudo apt install sshpass` |

Códigos de salida:
- `status` → siempre 0.
- `doctor` → **0** si no hay FAIL (aunque haya WARN), **1** si hay algún FAIL.
