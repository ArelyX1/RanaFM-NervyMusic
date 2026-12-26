"""`rana status`: instantanea de procesos, puertos, logs y ping."""

from __future__ import annotations

import typer

from rana.cli.rendering import console, status_table
from rana.diagnostics import build_status_service


def status() -> None:
    """Muestra procesos vivos, puertos UDP, tamano de logs y conectividad.

    Exit 1 si algun host configurado no responde.
    """
    service = build_status_service()
    report = service.report()
    console.print(status_table(report))
    unreachable = [h for h, ok in report.ping.items() if not ok]
    if unreachable:
        console.print(
            f"[red]sin respuesta:[/red] {', '.join(unreachable)}"
        )
        raise typer.Exit(1)
