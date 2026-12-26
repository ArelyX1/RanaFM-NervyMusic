"""Capacidad: inspeccionar y mantear los logs de /tmp (tmpfs = RAM)."""

from rana.logs.model import FuncLog, LogEntry, LogName, LOG_FUNCS
from rana.logs.service import LogError, LogService, matches
from rana.logs.wiring import build_log_service

__all__ = [
    "FuncLog",
    "LogEntry",
    "LogName",
    "LOG_FUNCS",
    "LogError",
    "LogService",
    "build_log_service",
    "matches",
]
