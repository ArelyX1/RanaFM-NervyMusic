"""`rana services`: iniciar/detener/ver los servicios de maestro y followers."""

from __future__ import annotations

from typing import Optional

import typer

from rana.cli.rendering import console, services_table
from rana.lifecycle import LifecycleError, build_lifecycle_service, parse_side

app = typer.Typer(help="Iniciar/detener los servicios del puente (midilink, relay, CAP_LOG)")


@app.command()
def start(
    side: str = typer.Argument(
        ..., help="Lado: pc1|maestro  ·  pc2|follower (uno por follower)"
    ),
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
        reports = service.start(parse_side(side), source=source, only=only, debug=debug)
    except (LifecycleError, ValueError) as exc:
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
    side: str = typer.Argument(
        ..., help="Lado: pc1|maestro  ·  pc2|follower (uno por follower)"
    ),
) -> None:
    """Detiene los servicios del lado indicado (mismo flujo que APAGAR_PC_*.sh)."""
    service = build_lifecycle_service()
    try:
        reports = service.stop(parse_side(side))
    except ValueError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1)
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
