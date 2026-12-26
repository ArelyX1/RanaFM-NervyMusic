"""Capacidad: iniciar/detener los servicios de PC1 y PC2."""

from ar3lyxl.lifecycle.model import Side, StartReport, StopReport
from ar3lyxl.lifecycle.service import LifecycleError, LifecycleService
from ar3lyxl.lifecycle.wiring import build_lifecycle_service

__all__ = [
    "Side",
    "StartReport",
    "StopReport",
    "LifecycleError",
    "LifecycleService",
    "build_lifecycle_service",
]
