"""Raices de composicion de diagnostico."""

from __future__ import annotations

from rana.diagnostics.adapters.linux_probe import LinuxProbe
from rana.diagnostics.service import DoctorService, StatusService
from rana.logs.adapters.tmpfs_log_store import TmpfsLogStore
from rana.shared.config import Settings, get_settings


def build_status_service(settings: Settings | None = None) -> StatusService:
    settings = settings or get_settings()
    return StatusService(
        probe=LinuxProbe(), log_store=TmpfsLogStore(settings), settings=settings
    )


def build_doctor_service(settings: Settings | None = None) -> DoctorService:
    settings = settings or get_settings()
    return DoctorService(
        probe=LinuxProbe(), log_store=TmpfsLogStore(settings), settings=settings
    )
