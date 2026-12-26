"""Raiz de composicion del lifecycle."""

from __future__ import annotations

from ar3lyxl.lifecycle.adapters.unix_process_manager import UnixProcessManager
from ar3lyxl.lifecycle.service import LifecycleService
from ar3lyxl.shared.config import Settings, get_settings


def build_lifecycle_service(settings: Settings | None = None) -> LifecycleService:
    return LifecycleService(pm=UnixProcessManager(), settings=settings or get_settings())
