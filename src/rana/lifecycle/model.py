"""Modelo de dominio del lifecycle."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Side(str, Enum):
    """Lado del puente (una maquina ejecuta un lado)."""

    pc1 = "pc1"
    pc2 = "pc2"


@dataclass(frozen=True)
class SpawnedProcess:
    """Proceso desprendido (start_new_session) por el lifecycle."""

    name: str
    pid: int
    argv: list[str]


@dataclass
class StartReport:
    side: str
    spawned: list[SpawnedProcess] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return bool(self.spawned)


@dataclass
class StopReport:
    side: str
    killed: int = 0
    notes: list[str] = field(default_factory=list)
