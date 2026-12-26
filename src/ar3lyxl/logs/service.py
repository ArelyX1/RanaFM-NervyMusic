"""Servicio de logs: valida nombres, delega en el LogStore y filtra por funcion."""

from __future__ import annotations

from typing import Iterator

from ar3lyxl.logs.model import FuncLog, LogEntry, LogName, LOG_FUNCS, matches
from ar3lyxl.logs.ports import LogStore


class LogError(ValueError):
    """Nombre de log desconocido."""


class LogService:
    def __init__(self, store: LogStore) -> None:
        self._store = store

    @staticmethod
    def resolve(names: list[str] | None) -> list[str]:
        """None/vacio -> todos los logs."""
        if not names:
            return [n.value for n in LogName]
        valid = {n.value for n in LogName}
        unknown = [n for n in names if n not in valid]
        if unknown:
            raise LogError(
                f"Log(s) desconocido(s): {', '.join(unknown)} "
                f"(validos: {', '.join(sorted(valid))})"
            )
        return names

    @staticmethod
    def functions() -> tuple[FuncLog, ...]:
        """Indice de funciones con tag de log (para `logs funcs`)."""
        return LOG_FUNCS

    def entries(self) -> list[LogEntry]:
        return self._store.entries()

    def tail(
        self, name: str, max_lines: int = 50, pattern: str | None = None
    ) -> list[str]:
        """Ultimas ``max_lines`` lineas; con patron, las ultimas coincidencias.

        Con filtro se escanea mas hacia atras (hasta 50 lineas por hit) para
        que ``max_lines`` se refiera a coincidencias, no a lineas leidas.
        """
        (ok,) = self.resolve([name])
        if not pattern:
            return self._store.read_tail(ok, max_lines)
        scanned = self._store.read_tail(ok, min(max(max_lines * 50, 500), 5000))
        hits = [ln for ln in scanned if matches(ln, pattern)]
        return hits[-max_lines:]

    def follow(self, name: str, pattern: str | None = None) -> Iterator[str]:
        """Lineas nuevas en vivo; con patron, solo las que coinciden."""
        (ok,) = self.resolve([name])
        for line in self._store.iter_follow(ok):
            if matches(line, pattern):
                yield line

    def grep(
        self, pattern: str, names: list[str] | None = None
    ) -> list[tuple[str, str]]:
        """Coincidencias de ``pattern`` en los logs indicados (o en todos).

        Recorre el archivo completo y devuelve ``(nombre_log, linea)``.
        """
        if not pattern or not pattern.strip():
            raise LogError("patron de busqueda vacio")
        result: list[tuple[str, str]] = []
        for name in self.resolve(names):
            for line in self._store.grep(name, pattern.strip()):
                result.append((name, line))
        return result

    def clear(self, names: list[str] | None = None) -> list[str]:
        return self._store.clear(self.resolve(names))

    def rotate(self, names: list[str] | None = None) -> list[str]:
        return self._store.rotate(self.resolve(names))
