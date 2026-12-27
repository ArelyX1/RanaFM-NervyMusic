# Qué MIDI viaja por el puente

## Uso

No hay comando: esto es lo que circula por los cables cuando todo está corriendo.

**Quién lo origina** lo decide el toggle de fuente (`rana source ...`,
ver [source.md](source.md)): por defecto **Mixxx**; en modo **manual** la
entrada de Mixxx se ignora (total o por función: `manual bpm,play`) y las
señales las emites tú — al mismo pipeline, así que viajan igual.

## Qué genera cada tramo

```
Mixxx ──MIDI──> midilink(PC1) ──UDP 5006──> relay(follower) ──MIDI──> midilink(follower) ──MIDI──> tus apps
                      │                                                     │
                      └────────── Ableton Link (tempo, beats, transporte) ──┘
```

### 1. Fuente → midilink (entrada, PC1)
Todo lo que emite el [mapping](mapping-mixxx.md): beats, BPM, VU, MTC, play/stop.
En modo manual esa entrada se ignora (por función o toda) y las señales
entran por el puerto de control UDP 9001 en su lugar
([source.md](source.md)).

### 2. midilink(PC1) → UDP 5006
**Todo el MIDI crudo** se reenvía tal cual a los followers (solo lo reenvía el maestro; el follower no, para no crear bucle).

### 3. Entrada → salida local (re-emisión, en ambos PC)
Todo lo que entra por `MIDILink input:Link` sale por `MIDILink output:Link`, **excepto las notas reservadas**:

| Nota reservada | Significado | Se re-emite |
|---|---|---|
| `0x30` | deck activo | no |
| `0x32` | beat | no |
| `0x34`, `0x36`, `0x37` | BPM | no |
| `0x38` | play/stop | no |

Se filtran para que los synths no reciban notas falsas (p. ej. el beat a cada pulso) y no se cree bucle con el emisor.

Todo lo demás **sí** se re-emite: notes, CC, pitch-bend, VU (`0x40`–`0x6C`), sysex/MTC…

### 4. Lo que genera midilink por su cuenta (ambos PC)
- `0xF8` — MIDI Clock 24 PPQN, al tempo de la sesión Link.
- `0xFA` / `0xFC` — Start/Stop del transporte (Mixxx play → Link start/stop sync → ambas máquinas).
