# Mapping de Mixxx — `Midi_for_light-scripts.js`

Script que Mixxx ejecuta para sacar el estado de los decks por MIDI hacia `midilink`.

## Uso

```bash
# instalar (una vez; conserva backup .orig)
bash general/INSTALAR_MIXXX_PC1.sh
```
Luego en Mixxx: *Preferencias → Controladores → Link → "MIDI for light" → Aplicar*.

Requisito: el puerto `Link` de midilink debe existir **antes** de abrir Mixxx
(`ar3lyxl services start pc1` primero).

## Qué genera (MIDI de salida, canal = setting `midi_channel`)

| Mensaje | Cuándo | Dato |
|---|---|---|
| Nota `0x30` | cambia el deck activo | `64 + deck` |
| Nota `0x32` (vel 100) / off | cada beat del deck activo | beat |
| Nota `0x34` | cada beat | BPM − 50 (hasta 177 BPM) |
| Notas `0x36` + `0x37` | cada beat | BPM × 10 en 2 bytes (res. 0.1) |
| Nota `0x38` | **play/stop**: `127` si suena algún deck, `0` si ninguno (y al cerrar Mixxx) | transporte |
| Notas `0x40`–`0x6C` | cada 40 ms | valores VU (mono/izq/der) |
| Sysex MTC fullframe | al moverse el playposition | posición `hh:mm:ss:ff` (25 fps) |

Además lee de Mixxx (no emite): `play`, `volume`, `crossfader`, `beat_active`, `playposition`.

## Configuración (settings del mapping)

`midi_channel` (1–16), `enable_beat`, `enable_bpm`, `enable_vu_*`, `enable_mtc_timecode`.
