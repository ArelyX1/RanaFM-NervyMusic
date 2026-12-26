"""Modelo de dominio del tempo."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TempoResult:
    """Resultado de un set-tempo aceptado."""

    bpm: float
    host: str
    port: int
