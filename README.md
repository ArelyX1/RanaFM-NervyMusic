# AR3LYXL — Bridge Mixxx → Ableton Link → MIDI Clock

PC1 manda el tempo de Mixxx a PC2 por Ableton Link y UDP. PC2 sigue ese tempo y lo reparte a todos tus programas (synth, Strudel, PD, Carla, Chataigne) como MIDI Clock / Link.

| | Host | IP LAN | Rol |
|---|---|---|---|
| PC1 (esta laptop) | `ady-serv` | `192.168.100.14` | **MAESTRO** (Mixxx) |
| PC2 | `adyx-srvpc` | `192.168.100.10` | **FOLLOWER** (synths) |

Usuario: `arelyxl` / contraseña: `elmomero123` (sudo incluido).

## Estructura
- `pc1/` — fuente Rust `midilink/` (con binario compilado) + `Midi_for_light-scripts.js` (mapping Mixxx parcheada).
- `pc2/` — binario `midilink` (`--follow`), `recv_midi_udp.py`, `chataigne_module/`.
- `general/` — todos los scripts de arranque, apagado, SETTEMPO, logs, instalación y deploy.

## Ejecución (en orden)

**1. PC1 — instalar mapping de Mixxx (una sola vez):**
```bash
bash general/INSTALAR_MIXXX_PC1.sh
```
Luego en Mixxx: *Preferencias → Controladores → dispositivo Link → "MIDI for light" → Aplicar* (o reiniciar Mixxx).

**2. PC1 — arrancar maestro:**
```bash
bash general/INICIAR_PC_A.sh
```
Abre Mixxx y pon un tema a sonar. Ver BPM: `bash general/VER_LOG_A.sh` → `Setting BPM bpm=... src=exact`.

**3. PC2 — copiar el repo y arrancar follower:**
```bash
bash general/DEPLOY_PC_B.sh          # desde PC1, copia AR3LYXL a PC2
# En PC2:
bash ~/Downloads/Repos/AR3LYXL/general/INICIAR_PC_B.sh
```
Ver BPM: `bash general/VER_LOG_B.sh`. Debe coincidir con PC1.

**4. BPM manual sin canción en Mixxx (desde cualquier PC):**
```bash
bash general/SETTEMPO.sh 194          # -> 192.168.100.14:9001 (PC1)
```
Se propaga a PC2 por Link. Rango 10–500 BPM.

**5. Apagar:**
```bash
bash general/APAGAR_PC_B.sh   # en PC2
bash general/APAGAR_PC_A.sh   # en PC1
```

## Detalles técnicos
- **Puertos**: UDP `5006` (MIDI crudo PC1→PC2), UDP `9001` (SETTEMPO→PC1), puerto ALSA virtual `MIDILink input/output:Link`.
- **BPM exacto sin límite**: Mixxx envía `0x36`/`0x37` (BPM×10 en 2 bytes, resolución 0.1, hasta ~409 BPM). Fallback: `0x34` (≤177 BPM) o intervalo entre beats con EMA.
- **MIDI Clock**: generador interno de 24 PPQN (`0xFA`/`0xF8`/`0xFC`) en `MIDILink output:Link`, sincronizado al tempo Link.
- **Logs**: los scripts de inicio muestran los logs **en vivo en la terminal** y además los guardan en `/tmp/midilink_a.log`, `/tmp/midilink_b.log`, `/tmp/midilink_udp_recv.log` (archivos normales, se truncan al iniciar). `VER_LOG_*` reabre el mismo log; para filtrar: `tail -f /tmp/midilink_b.log | grep --line-buffered peers`.
- **PC2 NO reenvía UDP** (`--follow`): evita el bucle `midilink → UDP → recv → midilink`.
- **Recompilar** (si editas `pc1/midilink/src/*.rs`): `cd pc1/midilink && cargo build --release`, y copiar `target/release/midilink` a `pc2/midilink` + `DEPLOY_PC_B.sh`.

## Solución rápida
- PC2 no sigue → verificar `ping 192.168.100.10`, que PC1 esté corriendo y que `aconnect -i` en PC2 muestre `MIDILink input` + `Link`.
- Mixxx no conecta → cerrar/abrir Mixxx o re-aplicar el preset `MIDI for light` sobre `Link` (el puerto de Rust debe existir ANTES de abrir Mixxx).
- Logs vacíos → mirar `/tmp/midilink_a.log` (PC1) o `/tmp/midilink_b.log` (PC2); el iniciador ya deja un `tail -f` en terminal.
