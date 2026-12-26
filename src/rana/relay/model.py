"""Modelo de dominio del relay (sin dependencias externas)."""

from __future__ import annotations

from dataclasses import dataclass, field
from time import monotonic


@dataclass(frozen=True)
class RelayOptions:
    """Opciones de arranque del relay."""

    bind_host: str = "0.0.0.0"
    listen_port: int = 5006
    midi_port: str = "MIDILink input:Link"


@dataclass
class RelayStats:
    """Contadores vivos del relay (la CLI los pinta en directo)."""

    total: int = 0
    errors: int = 0
    receive_errors: int = 0
    last_type: str = ""
    last_addr: str = ""
    last_error: str = ""
    last_rate: float = 0.0
    started_at: float = field(default_factory=monotonic)
    last_data_at: float = field(default_factory=monotonic)

    @property
    def idle_seconds(self) -> float:
        return monotonic() - self.last_data_at
