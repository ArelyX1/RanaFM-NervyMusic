# Diagnóstico — `status` y `doctor`

## Uso

```bash
python/.venv/bin/rana status    # instantánea
python/.venv/bin/rana doctor    # chequeos con arreglo sugerido
```

## Qué genera

**`status`** → tabla con cuatro filas:
- `procesos` — los vivos de este PC (midilink, relay, CAP_LOG, Mixxx, visores).
- `udp listen` — solo los puertos del proyecto si escuchan: `:5006` (relay) y `:9001` (SETTEMPO).
- `logs /tmp` — tamaño de `a`, `b`, `udp`.
- `ping` — `RANAFM_PC1_HOST` y **cada follower** de `RANAFM_UDP_TARGETS`, con ok / sin respuesta.

**`doctor`** → tabla de chequeos con nivel `OK / WARN / FAIL / INFO` y, si algo falla, la columna **Arreglo** con el comando exacto. Revisa:

| Check | Si falla sugiere |
|---|---|
| python / venv CLI | `pip install -e .` |
| midilink maestro / follower | `cargo build --release` / `rana deploy` |
| mapping Mixxx | `bash general/INSTALAR_MIXXX_PC1.sh` |
| /tmp tmpfs sin CAP_LOG | `rana services start pc1\|pc2` |
| logs cerca del tope | `rana logs rotate` |
| ping PC1 / follower | revisar la LAN |
| targets UDP / deploy hosts | `cp .env.example .env` y editar `RANAFM_*` |
| sshpass | `sudo apt install sshpass` |

Códigos de salida:
- `status` → **0** si todos los hosts configurados responden, **1** si alguno
  no responde (imprime `sin respuesta: <host>`).
- `doctor` → **0** si no hay FAIL (aunque haya WARN), **1** si hay algún FAIL.
- Cualquier comando sin configuración de red → **2** con mensaje `Config: …`.
