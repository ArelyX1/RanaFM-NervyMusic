"""`ar3lyxl set-tempo` (alias `tempo`): BPM manual en la sesion Link."""

from __future__ import annotations

from typing import Optional

import typer

from ar3lyxl.cli.rendering import console
from ar3lyxl.tempo import TempoError, build_tempo_service


def set_tempo(
    bpm: float = typer.Argument(..., help="BPM a escribir (10-500)"),
    host: Optional[str] = typer.Option(
        None, "--host", "-H", help="Host del midilink maestro"
    ),
    port: Optional[int] = typer.Option(
        None, "--port", "-p", help="Puerto de control SETTEMPO"
    ),
) -> None:
    """Escribe un BPM manual en la sesion Link del maestro (sin cancion en Mixxx)."""
    service = build_tempo_service(host=host, port=port)
    try:
        result = service.set_tempo(bpm)
    except TempoError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2)
    console.print(
        f"[green]OK[/green] SETTEMPO [bold]{result.bpm:g}[/bold] BPM "
        f"-> {result.host}:{result.port}"
    )
