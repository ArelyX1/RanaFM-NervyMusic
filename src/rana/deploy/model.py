"""Modelo de dominio del deploy."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class StepResult:
    name: str
    ok: bool
    detail: str = ""
    critical: bool = True  # pasos no criticos solo generan aviso


@dataclass
class DeployReport:
    host: str
    steps: list[StepResult] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return bool(self.steps) and all(
            s.ok for s in self.steps if s.critical
        )
