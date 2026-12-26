"""Puertos del deploy."""

from __future__ import annotations

from typing import Protocol

from ar3lyxl.deploy.model import DeployReport


class Deployer(Protocol):
    """Transporte que copia el repo a la maquina remota."""

    def deploy(self, host: str, setup_venv: bool = True) -> DeployReport: ...
