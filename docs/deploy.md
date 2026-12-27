# Deploy a los followers (PC B)

Copia el repo completo a un follower y deja la CLI instalada allí. Se corre en
**PC A** (PC1, maestro); no arranca ningún servicio, solo copia. El destino
sale de **`.env`** (`RANAFM_DEPLOY_HOSTS`, si no `RANAFM_UDP_TARGETS`):
sin IPs en el código.

## Uso

```bash
python/.venv/bin/rana deploy                      # al primer follower de .env
python/.venv/bin/rana deploy --host <ip_follower> # a uno concreto
python/.venv/bin/rana deploy --no-setup-venv      # solo copiar, sin venv remoto

# con N followers: uno por destino
for h in $(tr ',' ' ' <<< "$RANAFM_UDP_TARGETS"); do
  python/.venv/bin/rana deploy --host "${h%%:*}"
done

# script legado (solo copia, sin venv; host y credenciales de .env)
bash general/DEPLOY_PC_B.sh [host]
```

Si falta la configuración, la CLI imprime `Config: …` (con el arreglo) y sale
con **exit 2**.

## Antes de deployar: compilar Rust

`rana deploy` **copia tal cual lo que hay en disco local**: no compila nada.
El binario que usa el follower es `pc2/midilink` (está commiteado en el repo), así que
si cambiaste `pc1/midilink/src/*.rs` hay que regenerarlo **antes** del deploy:

```bash
cd pc1/midilink && cargo build --release       # 1) compilar en PC A
cp target/release/midilink ../../pc2/midilink  # 2) sincronizar el binario del follower
cd ../.. && git add pc2/midilink               # 3) commitearlo (opcional, pero
git commit -m "pc2: sincroniza binario"        #     así `git pull` en el follower también lo trae)
python/.venv/bin/rana deploy                   # 4) copiar a PC B
```

- **Sin ese paso el follower sigue corriendo el binario viejo**: el deploy solo copia
  archivos, `cargo` no se ejecuta en la remota.
- `rana doctor` lo detecta: el check `midilink follower` sale en **warn**
  `binario del follower desactualizado respecto al maestro` (compara fechas de
  `pc1/midilink/target/release/midilink` y `pc2/midilink`) con el fix
  `rana deploy (o bash general/DEPLOY_PC_B.sh)` — pero el paso de `cargo` y el
  `cp` siguen siendo tuyos, previo al deploy.
- Si el follower no tiene el binario, el check sale en **fail** con
  fix `cd pc1/midilink && cargo build --release`.
- Compilar en PC B solo tiene sentido si allí editas Rust (necesita el
  toolchain: `curl https://sh.rustup.rs | sh`); lo normal es compilar en PC A
  y copiar.
- Solo Python (`src/rana`, docs, scripts): no tocas Rust, con `git pull` o
  `rana deploy` basta (la instalación del venv es *editable*).

## Qué genera

Tabla de pasos en pantalla:

1. **crear directorio remoto** — `ssh … mkdir -p ~/Downloads/Repos` (usuario `RANAFM_DEPLOY_USER`, auth con `sshpass` y `RANAFM_DEPLOY_PASSWORD`).
2. **copiar repo → …** — `scp -r` de este repo a `~/Downloads/Repos/` (queda `~/Downloads/Repos/AR3LYXL`: el nombre de la carpeta remota es el de **esta** carpeta local, si la renombras cambia también allí).
3. **preparar venv remoto** (no crítico) — crea `python/.venv` en el follower y `pip install -e .`, para que `rana` funcione allí.

Resultado:
- Todo ok → `OK repo desplegado en <host>` (exit 0).
- Paso crítico falla → tabla con el detalle (`No route to host`, etc.) + `DEPLOY FALLIDO` (exit 1).
- Falla solo el venv → `AVISO: repo copiado, pero … fallo` (exit 0; el repo igual quedó copiado).

El `.env` viaja con el repo (`scp -r` copia todo), así que en el follower
`rana` y los scripts leen la misma configuración de red.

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

**En el follower (PC B, p.ej. PC2)** — tras el deploy, dentro del repo copiado:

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
