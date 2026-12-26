"""Raiz de composicion del lifecycle."""

from __future__ import annotations

from rana.lifecycle.adapters.unix_process_manager import UnixProcessManager
from rana.lifecycle.service import LifecycleService
from rana.shared.config import Settings, get_settings


def build_lifecycle_service(settings: Settings | None = None) -> LifecycleService:
    return LifecycleService(pm=UnixProcessManager(), settings=settings or get_settings())
