# Deploy a PC2

Copia el repo completo a PC2 y deja la CLI instalada allí. Se corre en **PC A**
(PC1) apuntando a PC B (PC2); no arranca ningún servicio, solo copia.

## Uso

```bash
python/.venv/bin/rana deploy
python/.venv/bin/rana deploy --host 192.168.100.10
python/.venv/bin/rana deploy --no-setup-venv   # solo copiar, sin venv remoto

# script legado (solo copia, sin venv)
bash general/DEPLOY_PC_B.sh [ip_pc2]
```

## Qué genera

Tabla de pasos en pantalla:

1. **crear directorio remoto** — `ssh … mkdir -p ~/Downloads/Repos` (usuario `arelyxl`, auth con `sshpass`).
2. **copiar repo → …** — `scp -r` de este repo a `~/Downloads/Repos/` (queda `~/Downloads/Repos/AR3LYXL`).
3. **preparar venv remoto** (no crítico) — crea `python/.venv` en PC2 y `pip install -e .`, para que `rana` funcione allí.

Resultado:
- Todo ok → `OK repo desplegado en 192.168.100.10` (exit 0).
- Paso crítico falla → tabla con el detalle (`No route to host`, etc.) + `DEPLOY FALLIDO` (exit 1).
- Falla solo el venv → `AVISO: repo copiado, pero … fallo` (exit 0; el repo igual quedó copiado).

## Después: iniciar en PC A y PC B

El deploy solo copia; los servicios se arrancan a mano en cada PC:

**En PC A (PC1, maestro)** — desde este repo (ya tiene el venv instalado):

```bash
python/.venv/bin/rana services start pc1     # midilink maestro + CAP_LOG
python/.venv/bin/rana services status        # ver qué hay corriendo
python/.venv/bin/rana logs follow a          # su log en vivo
python/.venv/bin/rana services stop pc1      # parar
```

**En PC B (PC2, follower)** — tras el deploy, dentro del repo copiado:

```bash
cd ~/Downloads/Repos/AR3LYXL
python/.venv/bin/rana services start pc2     # midilink follower + relay + CAP_LOG
python/.venv/bin/rana services status
python/.venv/bin/rana logs follow b          # (o: logs follow udp, para el relay)
python/.venv/bin/rana services stop pc2
```

- Arranque opcional solo en PC A: `services start pc1 --source manual [--only bpm,play] [--debug]`.
- Scripts legados equivalentes: `INICIAR_PC_A.sh` / `INICIAR_PC_B.sh`, `APAGAR_PC_A.sh` / `APAGAR_PC_B.sh`.

Detalle: [servicios.md](servicios.md), [logs.md](logs.md).
