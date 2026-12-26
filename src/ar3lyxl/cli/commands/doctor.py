"""`ar3lyxl doctor`: chequeos con sugerencias de arreglo (exit 1 si hay FAIL)."""

from __future__ import annotations

import typer

from ar3lyxl.cli.rendering import console, doctor_table
from ar3lyxl.diagnostics import Level, build_doctor_service


def doctor() -> None:
    """Diagnostica el entorno: venv, binarios, mapping, /tmp, red y herramientas."""
    service = build_doctor_service()
    checks = service.checks()
    console.print(doctor_table(checks))
    fails = [c for c in checks if c.level == Level.fail]
    warns = [c for c in checks if c.level == Level.warn]
    if fails:
        console.print(f"[red]{len(fails)} fallo(s), {len(warns)} aviso(s)[/red]")
        raise typer.Exit(1)
    if warns:
        console.print(f"[yellow]sin fallos, {len(warns)} aviso(s)[/yellow]")
    else:
        console.print("[green]todo en orden[/green]")
