"""Puertos de logs."""

from __future__ import annotations

from typing import Iterator, Protocol

from ar3lyxl.logs.model import LogEntry


class LogStore(Protocol):
    def entries(self) -> list[LogEntry]:
        """Inventario de todos los logs."""
        ...

    def read_tail(self, name: str, max_lines: int) -> list[str]:
        """Ultimas ``max_lines`` lineas del log."""
        ...

    def iter_follow(self, name: str, poll_seconds: float = 0.5) -> Iterator[str]:
        """Generador infinito de lineas nuevas (para logs follow)."""
        ...

    def grep(self, name: str, pattern: str, max_hits: int = 500) -> list[str]:
        """Lineas del log que contienen ``pattern`` (sin distincion de mayusculas)."""
        ...

    def clear(self, names: list[str]) -> list[str]:
        """Trunca los logs indicados; devuelve los nombres tocados."""
        ...

    def rotate(self, names: list[str]) -> list[str]:
        """Rota (> tope -> .1) y vacia; devuelve los nombres tocados."""
        ...
