"""Raiz de composicion de logs."""

from __future__ import annotations

from rana.logs.adapters.tmpfs_log_store import TmpfsLogStore
from rana.logs.service import LogService
from rana.shared.config import Settings, get_settings


def build_log_service(settings: Settings | None = None) -> LogService:
    return LogService(store=TmpfsLogStore(settings or get_settings()))
