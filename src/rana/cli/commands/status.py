"""`rana status`: instantanea de procesos, puertos, logs y ping."""

from __future__ import annotations

import typer

from rana.cli.rendering import console, status_table
from rana.diagnostics import build_status_service


def status() -> None:
    """Muestra procesos vivos, puertos UDP, tamano de logs y conectividad."""
    service = build_status_service()
    console.print(status_table(service.report()))
