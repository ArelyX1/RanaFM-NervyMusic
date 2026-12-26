"""Capacidad: estado del sistema (status) y diagnostico (doctor)."""

from ar3lyxl.diagnostics.model import CheckResult, Level, StatusReport
from ar3lyxl.diagnostics.service import DoctorService, StatusService
from ar3lyxl.diagnostics.wiring import build_doctor_service, build_status_service

__all__ = [
    "CheckResult",
    "Level",
    "StatusReport",
    "DoctorService",
    "StatusService",
    "build_doctor_service",
    "build_status_service",
]
