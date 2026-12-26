"""Raiz de composicion del deploy."""

from __future__ import annotations

from ar3lyxl.deploy.adapters.sshpass_deployer import SshpassDeployer
from ar3lyxl.deploy.service import DeployService
from ar3lyxl.shared.config import Settings, get_settings


def build_deploy_service(settings: Settings | None = None) -> DeployService:
    settings = settings or get_settings()
    return DeployService(deployer=SshpassDeployer(settings), settings=settings)
