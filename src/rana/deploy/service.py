"""Servicio de deploy: valida el host y delega en el Deployer."""

from __future__ import annotations

from rana.deploy.model import DeployReport
from rana.deploy.ports import Deployer
from rana.shared.config import Settings


class DeployError(RuntimeError):
    """Fallo de configuracion del deploy."""


class DeployService:
    def __init__(self, deployer: Deployer, settings: Settings) -> None:
        self._deployer = deployer
        self._s = settings

    def deploy(
        self, host: str | None = None, setup_venv: bool = True
    ) -> DeployReport:
        if host is None:
            # valida AR3LYXL_DEPLOY_HOSTS (o los followers) y credenciales
            target = self._s.require_deploy_targets()[0]
            self._s.require_deploy_password()
        else:
            target = host.strip()
            if not target:
                raise DeployError("Host de destino vacio")
        return self._deployer.deploy(target, setup_venv=setup_venv)
