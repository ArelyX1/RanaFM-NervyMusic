"""Adaptador: store de logs en /tmp con tope de tamano (tmpfs = RAM)."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Iterator

from rana.logs.model import LogEntry, LogName, matches, strip_ansi
from rana.shared.config import Settings


class TmpfsLogStore:
    """Los tres logs del puente con rotacion/truncado como CAP_LOG.sh."""

    def __init__(self, settings: Settings) -> None:
        self._paths: dict[str, Path] = {
            LogName.a.value: settings.log_a,
            LogName.b.value: settings.log_b,
            LogName.udp.value: settings.log_udp,
        }
        self._max_bytes = settings.log_max_bytes

    def _path(self, name: str) -> Path:
        return self._paths[name]

    def entries(self) -> list[LogEntry]:
        result = []
        for name, path in self._paths.items():
            exists = path.exists()
            size = path.stat().st_size if exists else 0
            result.append(LogEntry(name=name, path=path, exists=exists, size_bytes=size))
        return result

    def read_tail(self, name: str, max_lines: int) -> list[str]:
        path = self._path(name)
        if not path.exists():
            return []
        # efficiente: leer desde el final en bloques
        with open(path, "rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            block = 4096
            data = b""
            while size > 0 and data.count(b"\n") <= max_lines:
                step = min(block, size)
                size -= step
                fh.seek(size)
                data = fh.read(step) + data
        lines = data.splitlines()
        return [strip_ansi(ln.decode("utf-8", errors="replace")) for ln in lines[-max_lines:]]

    def iter_follow(self, name: str, poll_seconds: float = 0.5) -> Iterator[str]:
        path = self._path(name)
        offset = path.stat().st_size if path.exists() else 0
        while True:
            if not path.exists():
                time.sleep(poll_seconds)
                continue
            size = path.stat().st_size
            if size < offset:  # rotaron/truncaron el log
                offset = 0
            if size > offset:
                with open(path, "rb") as fh:
                    fh.seek(offset)
                    chunk = fh.read(size - offset)
                    offset = fh.tell()
                for ln in chunk.splitlines():
                    yield strip_ansi(ln.decode("utf-8", errors="replace"))
            else:
                time.sleep(poll_seconds)

    def grep(
        self, name: str, pattern: str | list[str], max_hits: int = 500
    ) -> list[str]:
        """Todas las lineas que contienen ``pattern`` (maximo ``max_hits``).

        Recorre el archivo completo (tope 5 MB), para encontrar eventos de
        funciones que estan lejos del final del log. Usa el mismo filtro
        que ``show``/``follow`` (sin ANSI ni comillas en los valores).
        """
        path = self._path(name)
        if not path.exists():
            return []
        hits: list[str] = []
        with open(path, "rb") as fh:
            for raw in fh:
                line = strip_ansi(raw.decode("utf-8", errors="replace").rstrip("\n"))
                if matches(line, pattern):
                    hits.append(line)
                    if len(hits) >= max_hits:
                        break
        return hits

    def clear(self, names: list[str]) -> list[str]:
        touched = []
        for name in names:
            path = self._path(name)
            try:
                path.write_text("")
                touched.append(name)
            except OSError:
                continue
        return touched

    def rotate(self, names: list[str]) -> list[str]:
        touched = []
        for name in names:
            path = self._path(name)
            try:
                if path.exists() and path.stat().st_size > self._max_bytes:
                    path.replace(path.with_name(path.name + ".1"))
                path.write_text("")
                touched.append(name)
            except OSError:
                continue
        return touched
