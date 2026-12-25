#!/bin/bash
# Instala el script parcheado de 'MIDI for light' en PC1 (BPM exacto 0.1 sin limite).
# Requiere sudo; conserva backup .orig. Luego recargar el preset en Mixxx.
REPO="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$REPO/pc1/Midi_for_light-scripts.js"
DST=/usr/share/mixxx/controllers/Midi_for_light-scripts.js
echo elmomero123 | sudo -S cp -n "$DST" "$DST.orig" 2>/dev/null
echo elmomero123 | sudo -S cp "$SRC" "$DST" 2>/dev/null
echo "Mapping instalada en $DST (backup: $DST.orig)"
echo "En Mixxx: Preferencias > Controladores > Link > Aplicar (o reiniciar Mixxx)"
