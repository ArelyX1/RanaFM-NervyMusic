"""Servicio de deploy: valida el host y delega en el Deployer."""

from __future__ import annotations

from ar3lyxl.deploy.model import DeployReport
from ar3lyxl.deploy.ports import Deployer
from ar3lyxl.shared.config import Settings


class DeployError(RuntimeError):
    """Fallo de configuracion del deploy."""


class DeployService:
    def __init__(self, deployer: Deployer, settings: Settings) -> None:
        self._deployer = deployer
        self._s = settings

    def deploy(
        self, host: str | None = None, setup_venv: bool = True
    ) -> DeployReport:
        target = (host or self._s.pc2_host).strip()
        if not target:
            raise DeployError("Host de destino vacio")
        return self._deployer.deploy(target, setup_venv=setup_venv)
