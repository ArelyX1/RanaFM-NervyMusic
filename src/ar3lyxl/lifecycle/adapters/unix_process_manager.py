"""Adaptador: gestion de procesos via pgrep/pkill/subprocess (Linux)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path


class UnixProcessManager:
    """Implementa el puerto ProcessManager con herramientas de sistema."""

    def spawn(
        self,
        argv: list[str],
        log_file: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> int:
        stdout = subprocess.DEVNULL
        handle = None
        if log_file is not None:
            handle = open(log_file, "ab", buffering=0)
            stdout = handle
        full_env = dict(os.environ)
        if env:
            full_env.update(env)
        try:
            proc = subprocess.Popen(
                argv,
                stdout=stdout,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                env=full_env,
                start_new_session=True,  # sobrevive a la salida de la CLI (como setsid)
            )
        finally:
            if handle is not None:
                handle.close()  # el hijo mantiene su propio fd
        return proc.pid

    def kill_patterns(self, patterns: list[tuple[str, str]]) -> int:
        killed = 0
        for mode, pattern in patterns:
            # Contar antes para poder informar aunque pkill no lo devuelva
            matches = self.list_matching(pattern, exact=(mode == "x"))
            if not matches:
                continue
            subprocess.run(
                ["pkill", "-9", f"-{mode}", pattern],
                capture_output=True,
                check=False,
            )
            killed += len(matches)
        return killed

    def list_matching(self, pattern: str, exact: bool = False) -> list[str]:
        # exact: nombre de proceso (comm) exacto como pkill -x; si no, cmdline completa
        flag = "-x" if exact else "-f"
        try:
            res = subprocess.run(
                ["pgrep", "-a", flag, pattern],
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError:
            return []
        return [ln for ln in res.stdout.splitlines() if ln.strip()]
