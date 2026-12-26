"""Puertos del tempo."""

from __future__ import annotations

from typing import Protocol


class TempoSink(Protocol):
    """Destino del comando de tempo (UDP de control de midilink)."""

    def send_tempo(self, bpm: float) -> None: ...
