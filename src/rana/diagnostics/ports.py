"""Puertos de diagnostico."""

from __future__ import annotations

from typing import Protocol


class SystemProbe(Protocol):
    """Lo que el diagnostico necesita saber del sistema."""

    def processes(self) -> list[str]:
        """Lineas 'pid cmdline' de todos los procesos del usuario."""
        ...

    def udp_listeners(self) -> list[str]:
        """Direcciones locales con puerto UDP escuchando (ej. 0.0.0.0:5006)."""
        ...

    def ping(self, host: str, timeout: float = 1.0) -> bool: ...

    def is_tmpfs(self, path: str) -> bool: ...

    def which(self, command: str) -> str | None: ...

    def run(self, argv: list[str], timeout: float = 10.0) -> tuple[int, str]:
        """Ejecuta un comando y devuelve (codigo, salida combinada)."""
        ...
