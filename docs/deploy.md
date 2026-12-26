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

## Instalación del venv

La CLI vive en un venv en `python/.venv` en cada PC. El Python del sistema
está bloqueado por PEP 668 (`externally-managed-environment`), así que sin
venv `pip install` falla: siempre se instala ahí.

Requisitos: `python3` ≥ 3.11 con `venv` (en Debian/Ubuntu:
`sudo apt install python3-venv`).

### PC A (local, una vez)

```bash
python3 -m venv python/.venv          # crear el venv
python/.venv/bin/pip install -e .     # instalar paquete + dependencias
python/.venv/bin/rana --help          # verificar que la CLI responde
```

- Tras un `git pull` o al añadir dependencias en `pyproject.toml`:
  repetir `python/.venv/bin/pip install -e .` (la instalación es
  *editable*: el código de `src/rana` se toma en vivo, sin reinstalar).
- `rana doctor` lo comprueba: el check `venv CLI` da `ok` si existe el
  venv y sus dependencias importan (`typer, rich, structlog, mido`); si
  falta, el fix que imprime es justo ese par de comandos.

### PC B (remoto, automático)

`rana deploy` lo hace solo como **paso 3 — "preparar venv remoto (CLI
rana)"** (no crítico), justo después de copiar el repo:

```bash
cd ~/Downloads/Repos/AR3LYXL
test -x python/.venv/bin/python || python3 -m venv python/.venv   # solo si no existe
python/.venv/bin/pip install -q -e .
```

- `rana deploy --no-setup-venv` lo salta (solo copia el repo).
- Si este paso falla, el deploy igual termina con `exit 0` y el aviso
  `AVISO: repo copiado, pero … fallo` — el repo quedó copiado, solo falta
  el venv.

### PC B (remoto, manual)

Si no usaste `--setup-venv` (o el paso falló), en PC B:

```bash
cd ~/Downloads/Repos/AR3LYXL
python3 -m venv python/.venv
python/.venv/bin/pip install -e .
python/.venv/bin/rana --help
```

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
