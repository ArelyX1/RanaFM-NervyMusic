"""Modelo de dominio de logs."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

# Secuencias ANSI que tracing escribe si la salida es una terminal.
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
# Campos con valor entrecomillado: funcion="deck" -> funcion=deck
_FIELD_RE = re.compile(r'(\w+)="([^"]*)"')


class LogName(str, Enum):
    """Logs gestionados por el puente."""

    a = "a"        # /tmp/midilink_a.log  (PC1 maestro)
    b = "b"        # /tmp/midilink_b.log  (PC2 follower)
    udp = "udp"    # /tmp/midilink_udp_recv.log (relay UDP->MIDI)


@dataclass(frozen=True)
class LogEntry:
    name: str
    path: Path
    exists: bool
    size_bytes: int

    @property
    def size_human(self) -> str:
        return human_size(self.size_bytes)


@dataclass(frozen=True)
class FuncLog:
    """Funcion del puente con su tag de log (campo ``funcion=``)."""

    name: str
    level: str   # info = siempre; debug = con RUST_LOG=midilink=debug
    desc: str


# Funciones que midilink etiqueta con ``funcion=<nombre>`` en sus lineas.
# Sirve de indice para `rana logs funcs` y para los filtros de
# `logs show/follow/grep` (tambien casan texto libre: "BPM", "Transport"...).
LOG_FUNCS: tuple[FuncLog, ...] = (
    FuncLog("fuente", "info", "cambios de fuente mixxx <-> manual"),
    FuncLog("bpm", "info", "Setting BPM (mixxx, beats, manual, set-tempo)"),
    FuncLog("play", "info", "transporte: play/stop y MIDI Start/Stop 0xFA/0xFC"),
    FuncLog("deck", "info", "cambio de deck activo (nota 0x30)"),
    FuncLog("beat", "info", "beats: nota 0x32, BEAT manual y auto-beat (max 1/s)"),
    FuncLog("note", "info", "notas y note-off hacia el puente (max 1/s)"),
    FuncLog("cc", "info", "control change (max 1/s)"),
    FuncLog("vu", "info", "niveles VU notas 0x40-0x6C (max 1/s)"),
    FuncLog("mtc", "info", "sysex MTC / timecode (max 1/s)"),
    FuncLog("sysex", "info", "sysex que no es MTC (max 1/s)"),
    FuncLog("poly", "info", "polypressure manual (0xA0) (max 1/s)"),
    FuncLog("pitch", "info", "pitch bend manual (0xE0) (max 1/s)"),
    FuncLog("press", "info", "aftertouch de canal manual (0xD0) (max 1/s)"),
    FuncLog("program", "info", "program change manual (0xC0) (max 1/s)"),
    FuncLog("raw", "info", "bytes MIDI crudos inyectados (RAW)"),
)


def strip_ansi(line: str) -> str:
    """Quita los codigos de color ANSI de una linea de log."""
    return _ANSI_RE.sub("", line)


def normalize(line: str) -> str:
    """Linea lista para comparar: sin ANSI y sin comillas en los valores.

    Asi ``funcion="deck"`` se busca como ``funcion=deck``.
    """
    return _FIELD_RE.sub(r"\1=\2", strip_ansi(line))


def matches(line: str, pattern: str | list[str] | None) -> bool:
    """Filtro por funcion: subcadena sin distincion de mayusculas.

    ``None``/vacio -> todo pasa. Con patron pasa solo la linea que lo
    contiene (p.ej. ``bpm`` casan ``funcion=bpm`` y ``Setting BPM``).

    Una lista de patrones es una union (OR): sirve para los flags
    multiples ``logs show a --note --cc``.
    """
    if not pattern:
        return True
    norm = normalize(line).lower()
    if isinstance(pattern, str):
        return pattern.lower() in norm
    return any(p.lower() in norm for p in pattern if p)


def human_size(num: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if abs(num) < 1024.0:
            return f"{num:.0f} {unit}" if unit == "B" else f"{num:.1f} {unit}"
        num /= 1024.0
    return f"{num:.1f} TB"
