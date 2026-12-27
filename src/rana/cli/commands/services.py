"""`rana services`: iniciar/detener/ver los servicios de PC1 y PC2."""

from __future__ import annotations

from typing import Optional

import typer

from rana.cli.rendering import console, services_table
from rana.lifecycle import LifecycleError, Side, build_lifecycle_service

app = typer.Typer(help="Iniciar/detener los servicios del puente (midilink, relay, CAP_LOG)")


@app.command()
def start(
    side: Side = typer.Argument(..., help="Lado a iniciar: pc1 | pc2"),
    source: Optional[str] = typer.Option(
        None, "--source", help="Fuente inicial (pc1): mixxx | manual"
    ),
    only: Optional[str] = typer.Option(
        None,
        "--only",
        help="Funciones manuales: bpm,play (vacio = todas; requiere --source manual)",
    ),
    debug: bool = typer.Option(
        False,
        "--debug",
        help="RUST_LOG=midilink=debug: detalle extra de beat, note, cc, vu, mtc (ver logs funcs)",
    ),
) -> None:
    """Arranca los servicios del lado indicado (mismo flujo que INICIAR_PC_*.sh)."""
    service = build_lifecycle_service()
    try:
        reports = service.start(side, source=source, only=only, debug=debug)
    except LifecycleError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1)
    for report in reports:
        console.print(f"[green]OK[/green] {report.side} iniciado")
        for proc in report.spawned:
            console.print(f"  - {proc.name} [dim](pid {proc.pid})[/dim]")
        for note in report.notes:
            console.print(f"  [dim]{note}[/dim]")


@app.command()
def stop(
    side: Side = typer.Argument(..., help="Lado a detener: pc1 | pc2"),
) -> None:
    """Detiene los servicios del lado indicado (mismo flujo que APAGAR_PC_*.sh)."""
    service = build_lifecycle_service()
    reports = service.stop(side)
    for report in reports:
        console.print(
            f"[green]OK[/green] {report.side} detenido "
            f"({report.killed} proceso(s) kill)"
        )


@app.command()
def status() -> None:
    """Muestra los procesos del puente vivos en esta maquina."""
    service = build_lifecycle_service()
    console.print(services_table(service.status()))
