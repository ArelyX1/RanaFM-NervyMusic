"""Adaptador: deploy por sshpass/scp (mismo mecanismo que DEPLOY_PC_B.sh).

Ademas prepara el venv de Python en la maquina remota para que la CLI
``ar3lyxl`` funcione ahi (paso no critico: si falla, el repo igual quedo copiado).
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from ar3lyxl.deploy.model import DeployReport, StepResult
from ar3lyxl.shared.config import Settings

_STEP_TIMEOUT = 600  # scp -r del repo por LAN


class SshpassDeployer:
    def __init__(self, settings: Settings) -> None:
        self._s = settings

    def deploy(self, host: str, setup_venv: bool = True) -> DeployReport:
        report = DeployReport(host=host)
        s = self._s
        dest = f"{s.deploy_user}@{host}"
        remote_dir = s.deploy_remote_dir
        repo_name = Path(s.repo_root).name
        env = {**os.environ, "SSHPASS": s.deploy_password}
        ssh_opts = ["-o", "StrictHostKeyChecking=no"]

        # 1) directorio remoto
        report.steps.append(
            self._step(
                "crear directorio remoto",
                ["sshpass", "-e", "ssh", *ssh_opts, dest, f"mkdir -p {remote_dir}"],
                env,
            )
        )

        # 2) copia del repo completo
        if report.steps[-1].ok:
            report.steps.append(
                self._step(
                    f"copiar repo -> {dest}:{remote_dir}/",
                    [
                        "sshpass",
                        "-e",
                        "scp",
                        "-r",
                        *ssh_opts,
                        str(s.repo_root),
                        f"{dest}:{remote_dir}/",
                    ],
                    env,
                )
            )

        # 3) venv + instalacion editable en la remota (no critico)
        if setup_venv and report.steps[-1].ok:
            remote_setup = (
                f"cd {remote_dir}/{repo_name} && "
                "(test -x python/.venv/bin/python || python3 -m venv python/.venv) && "
                "python/.venv/bin/pip install -q -e ."
            )
            step = self._step(
                "preparar venv remoto (CLI ar3lyxl)",
                ["sshpass", "-e", "ssh", *ssh_opts, dest, remote_setup],
                env,
            )
            report.steps.append(
                StepResult(step.name, step.ok, step.detail, critical=False)
            )
        return report

    @staticmethod
    def _step(name: str, argv: list[str], env: dict[str, str]) -> StepResult:
        try:
            res = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                env=env,
                timeout=_STEP_TIMEOUT,
                check=False,
            )
        except FileNotFoundError:
            return StepResult(name, False, "sshpass/ssh/scp no estan en el PATH")
        except subprocess.TimeoutExpired:
            return StepResult(name, False, f"timeout tras {_STEP_TIMEOUT}s")
        out = ((res.stdout or "") + (res.stderr or "")).strip()
        detail = out[-600:] if out else f"exit {res.returncode}"
        return StepResult(name, res.returncode == 0, detail)
