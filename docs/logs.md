# Logs

Los tres logs viven en `/tmp` (tmpfs = RAM), por eso siempre llevan tope de **5 MB**.

| Nombre | Archivo | Quién lo escribe |
|---|---|---|
| `a` | `/tmp/midilink_a.log` | midilink maestro (PC1) |
| `b` | `/tmp/midilink_b.log` | midilink follower (uno por follower) |
| `udp` | `/tmp/midilink_udp_recv.log` | relay UDP→MIDI |

## En qué PC corre cada comando

No hay logs remotos: **cada equipo solo ve los suyos** (el `a` nunca aparece
en un follower ni el `b` en PC1).

| PC | Rol | Logs que existen | Quién los escribe |
|---|---|---|---|
| **PC1** `ady-serv` | maestro: recibe Mixxx, manda Link y el UDP a los followers | **`a`** | `midilink` maestro (`rana services start pc1`) |
| **followers** (p.ej. `adyx-srvpc`) | follower + relay UDP→MIDI | **`b`** y **`udp`** | `midilink --follow` y el relay (`rana services start pc2`) |

```bash
# ── PC1 (maestro): todo contra el log `a` ──────────────────────────
rana logs                       # inventario: solo `a`
rana logs follow a --note       # notas que salen del maestro (Mixxx o `rana source`)
rana logs show a --bpm -n 100   # últimos cambios de tempo
rana logs follow --note         # sin log = todos los de PC1 → sigue `a`
rana logs grep --play           # busca en `a`

# ── FOLLOWER (uno por maquina): logs `b` y `udp` ───────────────────
rana logs                       # inventario: solo `b` y `udp`
rana logs follow b --bpm        # tempo de la sesión Link recibido
rana logs follow udp            # resumen del relay (cada 10 s, con funcion=)
rana logs grep --note udp       # ¿llegaron notas por UDP desde PC1?
rana logs follow --note         # sin log = todos del follower → `b` y `udp`

# Mal log para la PC → avisa en vez de quedarse colgado:
rana logs follow a note         # en el follower: "log a no existe en esta PC
                                #          (disponibles: b, udp)" + sugerencia
```

Comandos que dependen de la PC:

| Comando | PC |
|---|---|
| `rana services start\|stop pc1` (`--source`, `--only`, `--debug`) | PC1 |
| `rana source …` (`note`, `play`, `stop`, `bpm`, `vu`…), `rana set-tempo` (puerto de control 9001) | se emiten **hacia PC1** (funcionan desde cualquier equipo que alcance `RANAFM_CTL_HOST`) |
| `rana services start\|stop pc2` (follower + relay; también `start follower`) | follower |
| `rana logs …` | ambos: cada uno los de su PC (ver tabla de arriba) |
| `rana deploy` | de PC1 al follower |

## Uso

```bash
python/.venv/bin/rana logs                 # inventario: tamaño y tope de cada uno
python/.venv/bin/rana logs show b -n 100   # últimas 100 líneas de "b" (follower)
python/.venv/bin/rana logs follow b        # seguir en vivo (Ctrl+C sale)
python/.venv/bin/rana logs clear           # vaciar todos los de ESTA pc (o: logs clear udp a)
python/.venv/bin/rana logs rotate          # rotar todos los de ESTA pc (o: logs rotate b)
```

### Log de cada función (flags y filtro)

Cada línea lleva el tag `funcion=<nombre>`, y cada función tiene su **flag**
en `show`, `follow` y `grep` (uno por función: `--note`, `--bpm`, `--cc`…):

```bash
python/.venv/bin/rana logs funcs                    # índice de funciones
python/.venv/bin/rana logs show a --bpm             # (PC1) log de BPM
python/.venv/bin/rana logs show a --note --cc       # (PC1) varios: unión (OR)
python/.venv/bin/rana logs show a --deck -n 100     # (PC1) últimas 100 de deck
python/.venv/bin/rana logs show b --bpm             # (follower) tempo Link recibido
python/.venv/bin/rana logs follow --note            # (ambas) todos los logs de ESTA PC, solo notas
python/.venv/bin/rana logs follow b --play          # (follower) un log concreto
python/.venv/bin/rana logs grep --vu                # (ambas) busca en los logs de ESTA PC
python/.venv/bin/rana logs grep --note udp          # (follower) flags + log concreto
```

También sigue valiendo el **filtro de texto libre** (subcadena, sin distinguir
mayúsculas: sirve `bpm`, `Setting BPM` o `funcion=bpm`), y se puede combinar
con los flags (el texto se aplica **después**, en AND):

```bash
python/.venv/bin/rana logs show a bpm               # (PC1) texto solo
python/.venv/bin/rana logs follow a beat            # (PC1) beats en vivo
python/.venv/bin/rana logs grep funcion=deck        # (ambas) en los logs de ESTA PC
python/.venv/bin/rana logs grep "Transport" udp     # (follower) texto libre, log concreto
python/.venv/bin/rana logs show a --note "vel=101"  # (PC1) flag OR + texto AND
```

- Varios flags a la vez = **unión** (`--note --cc` muestra las dos funciones).
- Flags + texto = **AND**: primero deja pasar las funciones pedidas, luego esas
  líneas tienen que contener también el texto.
- Un texto que **empieza por `-`** (p. ej. un pitch negativo) se separa con `--`:
  `rana logs grep -- -819` (sin `--` el parser lo lee como opción:
  `No such option: -8`).
- `logs follow <algo>` sin nombre de log sigue **todos los logs de esta PC**
  (en el follower no existe `a`: si se pide un log que no está, avisa
  `log a no existe en esta PC (disponibles: b, udp)` y sugiere dónde sí está).

| Función | Nivel | Qué loguea |
|---|---|---|
| `fuente` | info | cambios de fuente `mixxx` ↔ `manual` |
| `bpm` | info | `Setting BPM` (Mixxx, beats, manual, set-tempo) |
| `play` | info | transporte: play/stop y `MIDI Start/Stop` 0xFA/0xFC |
| `deck` | info | cambio de deck activo (nota 0x30) |
| `beat` | info | beats: nota 0x32, `BEAT` manual y auto-beat (tope 1/s) |
| `note` | info | notas y note-off hacia el puente (tope 1/s) |
| `cc` | info | control change (tope 1/s) |
| `vu` | info | niveles VU (notas 0x40–0x6C) (tope 1/s) |
| `mtc` | info | sysex MTC / timecode (tope 1/s) |
| `sysex` | info | sysex que no es MTC (tope 1/s) |
| `poly` | info | polypressure manual (`POLY`, 0xA0) (tope 1/s) |
| `pitch` | info | pitch bend manual (`PITCH`, 0xE0) (tope 1/s) |
| `press` | info | aftertouch de canal manual (`PRESS`, 0xD0) (tope 1/s) |
| `program` | info | program change manual (`PROGRAM`, 0xC0) (tope 1/s) |
| `raw` | info | bytes crudos inyectados (`RAW`) |

- **info = siempre visible** (no hace falta `--debug`). Las funciones de alta
  frecuencia (note, vu, mtc…) se loguean **máx. 1 línea por segundo y tag**
  para que `/tmp` no crezca con horas de sesión; los comandos manuales del
  puerto de control (`rana source …`) salen **siempre**, sin tope.
- `--debug` (`rana services start pc1 --debug`) añade el detalle que se queda
  fuera del tope y las líneas a nivel `debug`.
- El filtro de `show` busca hacia atrás (hasta 50 líneas por coincidencia) para
  devolver las últimas `--lines` coincidencias; `grep` recorre el archivo
  completo (hasta 500 hits por log); `follow` solo deja pasar lo que coincida.
- El log en `/tmp` queda **sin colores ANSI** (se pintan solo en terminal), así
  que `grep`/pipes externos también funcionan.
- En el follower el relay (`udp`) etiqueta también con `funcion=` según el último
  mensaje MIDI recibido, así los mismos flags sirven en los dos equipos.

## Qué genera

- `logs` → tabla `Nombre | Archivo | Tamano | Tope` (en amarillo si pasó del 80 % del tope).
- `logs funcs` → tabla `Funcion | Nivel | Que loguea` + ejemplos con flags.
- `logs show` → las líneas del log; `sin coincidencias de 'funcion=note' en a`
  con el filtro (y `pero si hay en: logs show b …` si está en otro log);
  `log a vacio` sin filtro; `log udp no existe en esta PC (disponibles: a, b)`
  (exit 1) si el archivo no existe en esta máquina.
- `logs follow` → cabecera `siguiendo a, b filtrando 'funcion=note' (Ctrl+C…)`,
  luego las últimas `-H` líneas (`--- en vivo ---`) y las nuevas en directo;
  si rota/truncan el archivo, sigue desde el principio.
- `logs grep` → `<log> | <línea>` por cada hit + `N coincidencia(s) de '…'`;
  `sin coincidencias de '…'` (exit 0); sin patrón ni flags → `uso: …` (exit 2).
- `logs clear` → `OK vaciados: udp` (archivo a 0 B).
- `logs rotate` → si el log pasó de 5 MB lo mueve a `<nombre>.1` y lo vacía: `OK rotados: a, b, udp`.

Mientras los servicios corren, `CAP_LOG.sh` hace ese mismo corte solo cada 60 s.
