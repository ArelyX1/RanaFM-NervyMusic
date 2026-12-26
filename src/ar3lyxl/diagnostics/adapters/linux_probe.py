"""Adaptador: sondas de sistema Linux (pgrep, ss, ping, statvfs)."""

from __future__ import annotations

import os
import shutil
import subprocess


class LinuxProbe:
    def processes(self) -> list[str]:
        try:
            res = subprocess.run(
                ["pgrep", "-a", "-u", str(os.getuid()), "-f", "."],
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return []
        return [ln for ln in res.stdout.splitlines() if ln.strip()]

    def udp_listeners(self) -> list[str]:
        try:
            res = subprocess.run(
                ["ss", "-uln", "-H"],
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return []
        out = []
        for ln in res.stdout.splitlines():
            parts = ln.split()
            # UNCONN 0 0 0.0.0.0:5006 0.0.0.0:*
            if len(parts) >= 4 and parts[0].startswith("UNCONN"):
                out.append(parts[3])
        return out

    def ping(self, host: str, timeout: float = 1.0) -> bool:
        if not shutil.which("ping"):
            return False
        try:
            res = subprocess.run(
                ["ping", "-c", "1", "-W", str(max(1, int(timeout))), host],
                capture_output=True,
                check=False,
                timeout=timeout + 2,
            )
        except (subprocess.TimeoutExpired, OSError):
            return False
        return res.returncode == 0

    def is_tmpfs(self, path: str) -> bool:
        """True si ``path`` cae en un montaje tmpfs (lee /proc/mounts)."""
        target = os.path.realpath(path)
        best_mount = ""
        best_type = ""
        try:
            with open("/proc/mounts", encoding="utf-8") as fh:
                for line in fh:
                    parts = line.split()
                    if len(parts) < 3:
                        continue
                    mount, fstype = parts[1], parts[2]
                    mount_unescaped = mount.replace("\\040", " ")
                    if target == mount_unescaped or target.startswith(
                        mount_unescaped.rstrip("/") + "/"
                    ):
                        if len(mount_unescaped) >= len(best_mount):
                            best_mount, best_type = mount_unescaped, fstype
        except OSError:
            return False
        return best_type == "tmpfs"

    def which(self, command: str) -> str | None:
        return shutil.which(command)

    def run(self, argv: list[str], timeout: float = 10.0) -> tuple[int, str]:
        try:
            res = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                check=False,
                timeout=timeout,
            )
        except FileNotFoundError:
            return 127, f"no encontrado: {argv[0]}"
        except subprocess.TimeoutExpired:
            return 124, f"timeout tras {timeout}s"
        return res.returncode, ((res.stdout or "") + (res.stderr or "")).strip()
