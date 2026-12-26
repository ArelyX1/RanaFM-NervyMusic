"""Capacidad: inspeccionar y mantear los logs de /tmp (tmpfs = RAM)."""

from ar3lyxl.logs.model import FuncLog, LogEntry, LogName, LOG_FUNCS
from ar3lyxl.logs.service import LogError, LogService, matches
from ar3lyxl.logs.wiring import build_log_service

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
