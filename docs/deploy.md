# Deploy a PC2

Copia el repo completo a PC2 y deja la CLI instalada allí.

## Uso

```bash
python/.venv/bin/ar3lyxl deploy
python/.venv/bin/ar3lyxl deploy --host 192.168.100.10
python/.venv/bin/ar3lyxl deploy --no-setup-venv   # solo copiar, sin venv remoto

# script legado (solo copia, sin venv)
bash general/DEPLOY_PC_B.sh [ip_pc2]
```

## Qué genera

Tabla de pasos en pantalla:

1. **crear directorio remoto** — `ssh … mkdir -p ~/Downloads/Repos` (usuario `arelyxl`, auth con `sshpass`).
2. **copiar repo → …** — `scp -r` de este repo a `~/Downloads/Repos/` (queda `~/Downloads/Repos/AR3LYXL`).
3. **preparar venv remoto** (no crítico) — crea `python/.venv` en PC2 y `pip install -e .`, para que `ar3lyxl` funcione allí.

Resultado:
- Todo ok → `OK repo desplegado en 192.168.100.10` (exit 0).
- Paso crítico falla → tabla con el detalle (`No route to host`, etc.) + `DEPLOY FALLIDO` (exit 1).
- Falla solo el venv → `AVISO: repo copiado, pero … fallo` (exit 0; el repo igual quedó copiado).
