"""Raiz de composicion de logs."""

from __future__ import annotations

from ar3lyxl.logs.adapters.tmpfs_log_store import TmpfsLogStore
from ar3lyxl.logs.service import LogService
from ar3lyxl.shared.config import Settings, get_settings


def build_log_service(settings: Settings | None = None) -> LogService:
    return LogService(store=TmpfsLogStore(settings or get_settings()))
