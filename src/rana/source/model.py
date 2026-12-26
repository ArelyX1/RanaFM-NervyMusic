"""Modelo de dominio de la fuente de senales (toggle Mixxx <-> manual)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class SourceMode(str, Enum):
    """Quien manda: Mixxx (entrada MIDI) o llamadas manuales (UDP ctl)."""

    mixxx = "mixxx"
    manual = "manual"


class Function(str, Enum):
    """Funcion del puente que cada fuente puede controlar."""

    deck = "deck"   # cambio de deck activo (nota 0x30)
    beat = "beat"   # posicion de compas (nota 0x32)
    bpm = "bpm"     # tempo (0x34/0x36/0x37 o BPM manual)
    play = "play"   # transporte play/stop (nota 0x38)
    vu = "vu"       # niveles VU (notas 0x40-0x6C)
    note = "note"   # notas musicales (on/off/polypressure)
    cc = "cc"       # control change
    mtc = "mtc"     # timecode (sysex fullframe)
    midi = "midi"   # mensajes arbitrarios: pitch, aftertouch, program, sysex libre, raw


def parse_functions(spec: "list[str] | str | None") -> frozenset[Function]:
    """Parsea la lista de funciones del toggle.

    ``None``, cadena vacia o ``"all"`` -> todas. Acepta ``"bpm,play"``,
    ``"bpm play"`` o ``["bpm", "play"]``. Lanza ``ValueError`` con la
    lista de validas si hay un nombre desconocido.
    """
    if spec is None:
        return frozenset(Function)
    tokens = [spec] if isinstance(spec, str) else list(spec)
    funcs: set[Function] = set()
    for token in tokens:
        for piece in token.replace(",", " ").split():
            if not piece:
                continue
            if piece.lower() == "all":
                return frozenset(Function)
            try:
                funcs.add(Function(piece.lower()))
            except ValueError:
                valid = ", ".join(f.value for f in Function)
                raise ValueError(
                    f"funcion desconocida: '{piece}' (validas: {valid}, all)"
                ) from None
    if not funcs:
        raise ValueError("lista de funciones vacia")
    return frozenset(funcs)


@dataclass(frozen=True)
class SourceState:
    """Estado de la fuente (respuesta a ``SOURCE?``)."""

    mode: SourceMode
    funcs: frozenset[Function]  # solo en modo manual; vacio en mixxx

    @property
    def is_manual(self) -> bool:
        return self.mode is SourceMode.manual

    @classmethod
    def parse(cls, reply: str) -> "SourceState":
        """Parsea ``mixxx`` | ``manual all`` | ``manual bpm,play``."""
        tokens = reply.split()
        if not tokens:
            raise ValueError("respuesta de fuente vacia")
        if tokens[0] == SourceMode.mixxx.value:
            return cls(mode=SourceMode.mixxx, funcs=frozenset())
        if tokens[0] == SourceMode.manual.value:
            spec = tokens[1] if len(tokens) > 1 else "all"
            try:
                funcs = parse_functions(spec)
            except ValueError as exc:
                raise ValueError(f"respuesta de fuente no valida: {reply}") from exc
            return cls(mode=SourceMode.manual, funcs=funcs)
        raise ValueError(f"respuesta de fuente no valida: {reply}")

    def describe(self) -> str:
        """Texto legible: ``mixxx`` | ``manual (all)`` | ``manual (bpm, play)``."""
        if not self.is_manual:
            return "mixxx (todo desde Mixxx)"
        if self.funcs == frozenset(Function):
            return "manual (todas las funciones)"
        names = ", ".join(sorted(f.value for f in self.funcs))
        return f"manual ({names})"
