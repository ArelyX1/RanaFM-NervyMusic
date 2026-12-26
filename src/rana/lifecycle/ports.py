"""Puertos del lifecycle."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol


class ProcessManager(Protocol):
    """Gestion de procesos del sistema (spawn/detener/consultar)."""

    def spawn(
        self,
        argv: list[str],
        log_file: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> int:
        """Desprende un proceso (nueva sesion) y devuelve su PID."""
        ...

    def kill_patterns(self, patterns: list[tuple[str, str]]) -> int:
        """Mata procesos por patron ``(x|f, regex)`` como pkill; devuelve cuantos."""
        ...

    def list_matching(self, pattern: str, exact: bool = False) -> list[str]:
        """Lista 'pid cmdline' de los procesos que matchean (pgrep -af / -ax)."""
        ...
