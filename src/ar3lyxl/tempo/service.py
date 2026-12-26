"""Servicio de tempo: valida el BPM y lo delega en el sink."""

from __future__ import annotations

from ar3lyxl.tempo.model import TempoResult
from ar3lyxl.tempo.ports import TempoSink


class TempoError(ValueError):
    """BPM fuera del rango permitido (misma regla que midilink: 10-500)."""


class TempoService:
    def __init__(
        self,
        sink: TempoSink,
        host: str,
        port: int,
        min_bpm: float = 10.0,
        max_bpm: float = 500.0,
    ) -> None:
        self._sink = sink
        self.host = host
        self.port = port
        self.min_bpm = min_bpm
        self.max_bpm = max_bpm

    def set_tempo(self, bpm: float) -> TempoResult:
        """Escribe ``bpm`` en la sesion Link del maestro.

        Lanza ``TempoError`` si esta fuera de rango (regla de dominio).
        """
        if not (self.min_bpm <= bpm <= self.max_bpm):
            raise TempoError(
                f"BPM {bpm} fuera de rango ({self.min_bpm:g}-{self.max_bpm:g})"
            )
        self._sink.send_tempo(bpm)
        return TempoResult(bpm=bpm, host=self.host, port=self.port)
