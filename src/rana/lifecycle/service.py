"""Servicio de lifecycle: replica la logica de INICIAR_*/APAGAR_* en Python.

Los scripts de ``general/`` siguen siendo un frontend valido (mismo flujo,
mismos patrones de pkill, mismos logs); este servicio ofrece la misma
operacion programatica y sin bloquear en el ``tail -f`` final.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from rana.lifecycle.model import (
    Side,
    SpawnedProcess,
    StartReport,
    StopReport,
)
from rana.lifecycle.ports import ProcessManager
from rana.shared.config import Settings


class LifecycleError(RuntimeError):
    """Fallo de arranque/detencion (binario ausente, etc.)."""


class LifecycleService:
    def __init__(self, pm: ProcessManager, settings: Settings) -> None:
        self._pm = pm
        self._s = settings

    # ------------------------------------------------------------- start
    def start(
        self,
        side: Side,
        *,
        source: str | None = None,
        only: str | None = None,
        debug: bool = False,
    ) -> list[StartReport]:
        return [self._start_one(side, source=source, only=only, debug=debug)]

    def _start_one(
        self,
        side: Side,
        *,
        source: str | None = None,
        only: str | None = None,
        debug: bool = False,
    ) -> StartReport:
        if side == Side.pc1:
            return self._start_pc1(source=source, only=only, debug=debug)
        if side == Side.pc2:
            if source or only:
                raise LifecycleError("--source/--only solo aplican a pc1")
            return self._start_pc2(debug=debug)
        raise LifecycleError(f"Lado desconocido: {side}")

    def _start_pc1(
        self,
        *,
        source: str | None = None,
        only: str | None = None,
        debug: bool = False,
    ) -> StartReport:
        s = self._s
        self._require_bin(s.midilink_bin_pc1)
        report = StartReport(side="pc1")

        if source is not None and source not in {"mixxx", "manual"}:
            raise LifecycleError(f"Fuente invalida: {source} (mixxx|manual)")
        if only and source != "manual":
            raise LifecycleError("--only requiere --source manual")

        udp_csv = self._s.require_udp_targets()
        self._pm.kill_patterns(self._kill_patterns_pc1())
        time.sleep(1)
        self._rotate_or_truncate(s.log_a)
        report.notes.append(f"log {s.log_a} listo")
        report.notes.append(f"targets UDP: {udp_csv}")

        argv = [
            str(s.midilink_bin_pc1),
            "--udp-target",
            udp_csv,
            "--ctl-port",
            str(s.tempo_port),
        ]
        if source:
            argv += ["--source", source]
            if only:
                argv += ["--only", only]
            report.notes.append(
                f"fuente={source}" + (f" funciones={only}" if only else "")
            )

        pid = self._pm.spawn(
            argv,
            log_file=s.log_a,
            env={"RUST_LOG": "midilink=debug" if debug else "midilink=info"},
        )
        report.spawned.append(
            SpawnedProcess(
                name="midilink (maestro)",
                pid=pid,
                argv=["midilink", "--udp-target", udp_csv],
            )
        )
        if debug:
            report.notes.append("RUST_LOG=midilink=debug (detalle extra de beat/note/cc/vu/mtc)")
        time.sleep(2)

        pid = self._spawn_cap_log([s.log_a])
        if pid:
            report.spawned.append(
                SpawnedProcess(name="CAP_LOG", pid=pid, argv=["CAP_LOG.sh"])
            )
        return report

    def _start_pc2(self, *, debug: bool = False) -> StartReport:
        s = self._s
        self._require_bin(s.midilink_bin_pc2)
        report = StartReport(side="pc2")

        self._pm.kill_patterns(self._kill_patterns_pc2())
        time.sleep(1)
        self._rotate_or_truncate(s.log_b)
        self._rotate_or_truncate(s.log_udp)
        report.notes.append(f"logs {s.log_b.name}, {s.log_udp.name} listos")

        pid = self._pm.spawn(
            [str(s.midilink_bin_pc2), "--follow"],
            log_file=s.log_b,
            env={"RUST_LOG": "midilink=debug" if debug else "midilink=info"},
        )
        report.spawned.append(
            SpawnedProcess(name="midilink (follower)", pid=pid, argv=["midilink", "--follow"])
        )
        time.sleep(2)  # los puertos ALSA virtuales deben existir antes del relay

        # Relay UDP->MIDI: shim legado (python3 de sistema + mido, sin venv)
        shim = s.legacy_relay_shim
        if shim.exists():
            pid = self._pm.spawn(
                [
                    sys.executable,
                    str(shim),
                    str(s.relay_port),
                    s.relay_midi_port,
                ],
                log_file=s.log_udp,
            )
            report.spawned.append(
                SpawnedProcess(name="relay UDP->MIDI", pid=pid, argv=[shim.name])
            )
        else:
            report.notes.append(f"AVISO: no existe {shim} (relay no iniciado)")
        time.sleep(2)

        pid = self._spawn_cap_log([s.log_b, s.log_udp])
        if pid:
            report.spawned.append(
                SpawnedProcess(name="CAP_LOG", pid=pid, argv=["CAP_LOG.sh"])
            )
        return report

    # -------------------------------------------------------------- stop
    def stop(self, side: Side) -> list[StopReport]:
        return [self._stop_one(side)]

    def _stop_one(self, side: Side) -> StopReport:
        if side == Side.pc1:
            patterns = self._kill_patterns_pc1()
            fifos = [Path("/tmp/midilink_a.fifo")]
        elif side == Side.pc2:
            patterns = self._kill_patterns_pc2()
            fifos = [Path("/tmp/midilink_b.fifo"), Path("/tmp/midilink_udp_recv.fifo")]
        else:
            raise LifecycleError(f"Lado desconocido: {side}")
        killed = self._pm.kill_patterns(patterns)
        for fifo in fifos:
            fifo.unlink(missing_ok=True)
        return StopReport(side=side.value, killed=killed)

    # ------------------------------------------------------------ status
    def status(self) -> dict[str, dict[str, list[str]]]:
        """Procesos vivos por lado y servicio ('' si no hay ninguno).

        En una maquina solo corre un lado: se distingue midilink maestro
        (sin --follow) de follower (con --follow), y CAP_LOG por el log que
        vigila.
        """
        s = self._s
        midilink = self._pm.list_matching("midilink", exact=True)
        cap_log = self._pm.list_matching("CAP_LOG.sh")
        return {
            "pc1": {
                "midilink": [m for m in midilink if "--follow" not in m],
                "cap_log": [m for m in cap_log if s.log_a.name in m],
                "visor": self._pm.list_matching(f"tail -f {s.log_a}"),
            },
            "pc2": {
                "midilink": [m for m in midilink if "--follow" in m],
                "relay": (
                    self._pm.list_matching("recv_midi_udp.py")
                    + self._pm.list_matching("rana relay")
                ),
                "cap_log": [m for m in cap_log if s.log_b.name in m],
                "visor": self._pm.list_matching(f"tail -f {s.log_b}"),
            },
        }

    # ----------------------------------------------------------- helpers
    def _kill_patterns_pc1(self) -> list[tuple[str, str]]:
        return [
            ("x", "midilink"),
            ("f", f"tail -f {self._s.log_a}"),
            ("f", "CAP_LOG.sh"),
        ]

    def _kill_patterns_pc2(self) -> list[tuple[str, str]]:
        return [
            ("x", "midilink"),
            ("f", "recv_midi_udp.py"),
            ("f", "rana relay"),
            ("f", f"tail -f {self._s.log_b}"),
            ("f", "CAP_LOG.sh"),
        ]

    def _require_bin(self, path: Path) -> None:
        if not path.is_file() or not os.access(path, os.X_OK):
            raise LifecycleError(
                f"Binario no encontrado o sin permisos de ejecucion: {path} "
                "(compilar con: cargo build --release en pc1/midilink)"
            )

    def _rotate_or_truncate(self, log: Path) -> None:
        """Rotacion simple como en los scripts: > tope -> copia .1; luego vacia."""
        max_bytes = self._s.log_max_bytes
        try:
            if log.exists() and log.stat().st_size > max_bytes:
                log.replace(log.with_name(log.name + ".1"))
        except OSError:
            pass
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("")

    def _spawn_cap_log(self, logs: list[Path]) -> int | None:
        script = self._s.general_dir / "CAP_LOG.sh"
        if not script.is_file():
            return None
        argv = ["bash", str(script), str(self._s.log_max_bytes)]
        argv.extend(str(p) for p in logs)
        return self._pm.spawn(argv)
