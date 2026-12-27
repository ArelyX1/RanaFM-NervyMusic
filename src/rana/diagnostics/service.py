"""Servicios de estado e diagnostico del puente."""

from __future__ import annotations

import sys

from rana.diagnostics.model import CheckResult, Level, StatusReport
from rana.diagnostics.ports import SystemProbe
from rana.logs.ports import LogStore
from rana.shared.config import Settings

_PROCESS_KEYWORDS = (
    "midilink",
    "recv_midi_udp.py",
    "rana relay",
    "CAP_LOG.sh",
    "mixxx",
    "tail -f /tmp/midilink",
)


class StatusService:
    """Instantanea rapida: procesos, puertos UDP, logs y ping."""

    def __init__(
        self,
        probe: SystemProbe,
        log_store: LogStore,
        settings: Settings,
    ) -> None:
        self._probe = probe
        self._logs = log_store
        self._s = settings

    def report(self) -> StatusReport:
        procs = [
            line
            for line in self._probe.processes()
            if any(kw in line for kw in _PROCESS_KEYWORDS)
        ]
        # Solo los puertos del proyecto (el resto de la maquina es ruido)
        relevant = {f":{self._s.relay_port}", f":{self._s.tempo_port}"}
        listeners = [
            x for x in self._probe.udp_listeners() if any(x.endswith(r) for r in relevant)
        ]
        logs = [
            (e.name, e.size_human if e.exists else "-", e.exists)
            for e in self._logs.entries()
        ]
        ping: dict[str, bool] = {}
        for host in self._ping_hosts():
            ping[host] = self._probe.ping(host)
        return StatusReport(processes={"procesos": procs}, listeners=listeners, logs=logs, ping=ping)

    def _ping_hosts(self) -> list[str]:
        """PC1 + N followers (los vacios se omiten)."""
        return [h for h in (self._s.pc1_host, *self._s.follower_hosts) if h]


class DoctorService:
    """Chequeos con sugerencias de arreglo; hay algun FAIL -> exit 1."""

    def __init__(
        self,
        probe: SystemProbe,
        log_store: LogStore,
        settings: Settings,
    ) -> None:
        self._probe = probe
        self._logs = log_store
        self._s = settings

    def checks(self) -> list[CheckResult]:
        checks: list[CheckResult] = []
        checks.extend(self._check_python())
        checks.extend(self._check_binaries())
        checks.extend(self._check_mapping())
        checks.extend(self._check_tmpfs())
        checks.extend(self._check_logs())
        checks.extend(self._check_network())
        checks.extend(self._check_tools())
        return checks

    @property
    def has_fail(self) -> list[CheckResult]:
        return [c for c in self.checks() if c.level == Level.fail]

    # ------------------------------------------------------------- checks
    def _check_python(self) -> list[CheckResult]:
        out = [CheckResult("python", Level.ok, f"{sys.version.split()[0]} (>=3.11)")]
        venv_py = self._s.repo_root / "python/.venv/bin/python"
        venv_cli = self._s.repo_root / "python/.venv/bin/rana"
        if not venv_cli.is_file():
            out.append(
                CheckResult(
                    "venv CLI",
                    Level.warn,
                    f"no hay venv en {venv_py.parent}",
                    fix="python3 -m venv python/.venv && python/.venv/bin/pip install -e .",
                )
            )
            return out
        code, _ = self._probe.run(
            [str(venv_py), "-c", "import typer, rich, structlog, mido"], timeout=20
        )
        if code == 0:
            out.append(CheckResult("venv CLI", Level.ok, "dependencias importables"))
        else:
            out.append(
                CheckResult(
                    "venv CLI",
                    Level.fail,
                    "faltan dependencias en el venv",
                    fix="python/.venv/bin/pip install -e .",
                )
            )
        return out

    def _check_binaries(self) -> list[CheckResult]:
        out: list[CheckResult] = []
        bin1, bin2 = self._s.midilink_bin_pc1, self._s.midilink_bin_pc2
        if bin1.is_file():
            out.append(CheckResult("midilink PC1", Level.ok, str(bin1)))
        else:
            out.append(
                CheckResult(
                    "midilink PC1",
                    Level.fail,
                    "no compilado",
                    fix="cd pc1/midilink && cargo build --release",
                )
            )
        if bin2.is_file():
            if bin1.is_file() and bin1.stat().st_mtime > bin2.stat().st_mtime + 1:
                out.append(
                    CheckResult(
                        "midilink follower",
                        Level.warn,
                        "binario del follower desactualizado respecto al maestro",
                        fix="rana deploy  (o bash general/DEPLOY_PC_B.sh)",
                    )
                )
            else:
                out.append(CheckResult("midilink follower", Level.ok, str(bin2)))
        else:
            out.append(
                CheckResult(
                    "midilink follower",
                    Level.warn,
                    "no existe en este repo",
                    fix="rana deploy",
                )
            )
        return out

    def _check_mapping(self) -> list[CheckResult]:
        src, dst = self._s.mapping_js, self._s.mapping_installed
        if not src.is_file():
            return [CheckResult("mapping Mixxx", Level.warn, f"no esta {src}")]
        if not dst.is_file():
            return [
                CheckResult(
                    "mapping Mixxx",
                    Level.warn,
                    "no instalada en Mixxx",
                    fix="bash general/INSTALAR_MIXXX_PC1.sh",
                )
            ]
        if src.read_bytes() == dst.read_bytes():
            return [CheckResult("mapping Mixxx", Level.ok, "instalada y sincronizada")]
        return [
            CheckResult(
                "mapping Mixxx",
                Level.warn,
                "instalada pero distinta del repo",
                fix="bash general/INSTALAR_MIXXX_PC1.sh",
            )
        ]

    def _check_tmpfs(self) -> list[CheckResult]:
        if not self._probe.is_tmpfs("/tmp"):
            return [CheckResult("/tmp", Level.info, "no es tmpfs (los logs no usan RAM)")]
        caps = [
            e.name
            for e in self._logs.entries()
            if e.exists and e.size_bytes > int(self._s.log_max_bytes * 0.8)
        ]
        cap_running = any("CAP_LOG.sh" in p for p in self._probe.processes())
        if not cap_running:
            return [
                CheckResult(
                    "/tmp tmpfs + sin CAP_LOG",
                    Level.warn,
                    "los logs crecen en RAM; el tope de 5 MB no esta activo",
                    fix="rana services start pc1|pc2 (inicia CAP_LOG)",
                )
            ]
        if caps:
            return [
                CheckResult(
                    "/tmp tmpfs + CAP_LOG",
                    Level.warn,
                    f"log(s) cerca del tope: {', '.join(caps)}",
                    fix="rana logs rotate",
                )
            ]
        return [CheckResult("/tmp tmpfs + CAP_LOG", Level.ok, "tope de 5 MB activo")]

    def _check_logs(self) -> list[CheckResult]:
        missing = [e.name for e in self._logs.entries() if not e.exists]
        if missing:
            return [
                CheckResult(
                    "logs",
                    Level.info,
                    f"aun no creados: {', '.join(missing)} (se generan al iniciar servicios)",
                )
            ]
        return [CheckResult("logs", Level.ok, "los tres logs existen")]

    def _check_network(self) -> list[CheckResult]:
        out: list[CheckResult] = []
        if self._s.pc1_host:
            out.extend(self._ping_check("PC1", self._s.pc1_host))
        else:
            out.append(
                CheckResult(
                    "ping PC1",
                    Level.warn,
                    "RANAFM_PC1_HOST vacio",
                    fix="cp .env.example .env  y editar RANAFM_PC1_HOST",
                )
            )
        for i, host in enumerate(self._s.follower_hosts, 1):
            out.extend(self._ping_check(f"follower {i}", host))
        out.extend(self._check_targets())
        return out

    def _ping_check(self, label: str, host: str) -> list[CheckResult]:
        if self._probe.ping(host):
            return [CheckResult(f"ping {label}", Level.ok, host)]
        return [
            CheckResult(
                f"ping {label}",
                Level.warn,
                f"{host} no responde",
                fix="revisa la LAN/cable",
            )
        ]

    def _check_targets(self) -> list[CheckResult]:
        """Config de red presente (.env / RANAFM_*): sin ella nada funciona."""
        out: list[CheckResult] = []
        if self._s.udp_targets:
            out.append(
                CheckResult(
                    "targets UDP",
                    Level.ok,
                    f"{len(self._s.udp_targets)}: {', '.join(self._s.udp_targets)}",
                )
            )
        else:
            out.append(
                CheckResult(
                    "targets UDP",
                    Level.warn,
                    "RANAFM_UDP_TARGETS vacio (el maestro no reenviara MIDI)",
                    fix="cp .env.example .env  y editar RANAFM_UDP_TARGETS",
                )
            )
        if self._s.deploy_targets:
            origen = (
                "RANAFM_DEPLOY_HOSTS"
                if self._s.deploy_hosts
                else "heredado de RANAFM_UDP_TARGETS"
            )
            out.append(
                CheckResult(
                    "deploy hosts",
                    Level.ok,
                    f"{', '.join(self._s.deploy_targets)} ({origen})",
                )
            )
        else:
            out.append(
                CheckResult(
                    "deploy hosts",
                    Level.warn,
                    "RANAFM_DEPLOY_HOSTS vacio (rana deploy no funcionara)",
                    fix="cp .env.example .env  y editar RANAFM_DEPLOY_HOSTS",
                )
            )
        return out

    def _check_tools(self) -> list[CheckResult]:
        out = []
        if self._probe.which("sshpass"):
            out.append(CheckResult("sshpass", Level.ok, "deploy disponible"))
        else:
            out.append(
                CheckResult(
                    "sshpass",
                    Level.warn,
                    "sin sshpass: el deploy a los followers no funcionara",
                    fix="sudo apt install sshpass",
                )
            )
        listeners = self._probe.udp_listeners()
        if any(":9001" in x for x in listeners):
            out.append(CheckResult("SETTEMPO :9001", Level.ok, "escuchando (maestro)"))
        else:
            out.append(CheckResult("SETTEMPO :9001", Level.info, "no escuchando (¿follower?)"))
        if any(":5006" in x for x in listeners):
            out.append(CheckResult("relay UDP :5006", Level.ok, "escuchando"))
        else:
            out.append(
                CheckResult(
                    "relay UDP :5006",
                    Level.info,
                    "no escuchando (arrancar con rana services start pc2)",
                )
            )
        return out
