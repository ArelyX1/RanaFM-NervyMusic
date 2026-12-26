"""Modelo de dominio de diagnostico."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Level(str, Enum):
    ok = "ok"
    warn = "warn"
    fail = "fail"
    info = "info"


@dataclass(frozen=True)
class CheckResult:
    name: str
    level: Level
    message: str
    fix: str = ""


@dataclass
class StatusReport:
    """Instantanea del sistema para `ar3lyxl status`."""

    processes: dict[str, list[str]] = field(default_factory=dict)
    listeners: list[str] = field(default_factory=list)
    logs: list[tuple[str, str, bool]] = field(default_factory=list)  # (nombre, tamano, existe)
    ping: dict[str, bool] = field(default_factory=dict)

    @property
    def running_count(self) -> int:
        return sum(len(v) for v in self.processes.values())
