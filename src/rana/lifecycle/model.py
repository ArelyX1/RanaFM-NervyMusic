"""Modelo de dominio del lifecycle."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Side(str, Enum):
    """Lado del puente (una maquina ejecuta un lado).

    ``pc2`` es el lado **follower**: como hay N followers, cada maquina
    follower corre su propio ``pc2``.
    """

    pc1 = "pc1"
    pc2 = "pc2"


#: Alias aceptados en la CLI (el rol manda, no el nombre historico).
_SIDE_ALIASES: dict[str, Side] = {
    "pc1": Side.pc1,
    "master": Side.pc1,
    "maestro": Side.pc1,
    "pc2": Side.pc2,
    "follower": Side.pc2,
    "followers": Side.pc2,
}


def parse_side(value: str) -> Side:
    """``"follower"`` / ``"pc2"`` -> ``Side.pc2`` (y lo mismo para el maestro)."""
    key = (value or "").strip().lower()
    if key in _SIDE_ALIASES:
        return _SIDE_ALIASES[key]
    raise ValueError(
        f"lado invalido: {value} (usa: pc1|maestro o pc2|follower)"
    )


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
