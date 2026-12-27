"""Servicio de logs: valida nombres, delega en el LogStore y filtra por funcion."""

from __future__ import annotations

from typing import Iterator

from rana.logs.model import FuncLog, LogEntry, LogName, LOG_FUNCS, matches
from rana.logs.ports import LogStore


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

    def existing(self) -> list[str]:
        """Logs cuyo archivo existe en ESTA PC.

        En PC1 vive `a` (maestro); en PC2 viven `b` y `udp` (follower+relay).
        Sirve para no dejar colgado un `logs follow` apuntando a un log que
        nunca va a existir en esta maquina.
        """
        return [e.name for e in self.entries() if e.exists]

    def tail(
        self,
        name: str,
        max_lines: int = 50,
        pattern: str | list[str] | None = None,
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

    def follow(
        self, name: str, pattern: str | list[str] | None = None
    ) -> Iterator[str]:
        """Lineas nuevas en vivo; con patron, solo las que coinciden."""
        (ok,) = self.resolve([name])
        for line in self._store.iter_follow(ok):
            if matches(line, pattern):
                yield line

    def grep(
        self, pattern: str | list[str], names: list[str] | None = None
    ) -> list[tuple[str, str]]:
        """Coincidencias de ``pattern`` en los logs indicados (o en todos).

        Recorre el archivo completo y devuelve ``(nombre_log, linea)``.
        Una lista de patrones se une con OR (flags multiples).
        """
        if not pattern or (
            isinstance(pattern, str) and not pattern.strip()
        ) or (
            isinstance(pattern, list) and not any(p.strip() for p in pattern)
        ):
            raise LogError("patron de busqueda vacio")
        pat: str | list[str] = (
            pattern.strip()
            if isinstance(pattern, str)
            else [p.strip() for p in pattern]
        )
        result: list[tuple[str, str]] = []
        for name in self.resolve(names):
            for line in self._store.grep(name, pat):
                result.append((name, line))
        return result

    def clear(self, names: list[str] | None = None) -> list[str]:
        return self._store.clear(self.resolve(names))

    def rotate(self, names: list[str] | None = None) -> list[str]:
        return self._store.rotate(self.resolve(names))
