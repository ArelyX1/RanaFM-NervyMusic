"""`ar3lyxl logs`: listar, ver, seguir, limpiar y rotar los logs de /tmp."""

from __future__ import annotations

from typing import Optional

import typer

from ar3lyxl.cli.rendering import console, logs_table
from ar3lyxl.logs import LogError, LogName, LogService, build_log_service
from ar3lyxl.shared.config import get_settings
from rich.table import Table

app = typer.Typer(help="Logs del puente en /tmp (tmpfs: siempre con tope 5 MB)")

_NamesArg = Optional[list[str]]


@app.callback(invoke_without_command=True)
def _root(
    ctx: typer.Context,
) -> None:
    """Sin subcomando: inventario de logs."""
    if ctx.invoked_subcommand is None:
        _list()


def _list() -> None:
    service = build_log_service()
    console.print(logs_table(service.entries(), get_settings().log_max_bytes))


@app.command("list")
def list_cmd() -> None:
    """Inventario de logs con tamano y tope."""
    _list()


@app.command()
def show(
    name: LogName = typer.Argument(..., help="Log a mostrar: a | b | udp"),
    filtro: Optional[str] = typer.Argument(
        None, help="Funcion/texto a filtrar: bpm, deck, play, vu... (ver funcs)"
    ),
    lines: int = typer.Option(50, "--lines", "-n", help="Lineas a mostrar"),
) -> None:
    """Ultimas lineas de un log (con filtro por funcion: logs show a bpm)."""
    service = build_log_service()
    content = service.tail(name.value, max_lines=lines, pattern=filtro)
    if not content:
        if filtro:
            console.print(f"[dim]sin coincidencias de '{filtro}' en {name.value}[/dim]")
        else:
            console.print(f"[dim]log {name.value} vacio o inexistente[/dim]")
        return
    for line in content:
        # markup=False: los logs contienen [ok], [idle]... que rich parsearia
        # soft_wrap: no partir lineas largas (copia/pipe limpio)
        console.print(line, markup=False, highlight=False, soft_wrap=True)


@app.command()
def follow(
    name: LogName = typer.Argument(..., help="Log a seguir: a | b | udp"),
    filtro: Optional[str] = typer.Argument(
        None, help="Funcion/texto a filtrar: bpm, deck, play, vu... (ver funcs)"
    ),
) -> None:
    """Sigue un log en vivo (Ctrl+C para salir); con filtro, solo esa funcion."""
    service = build_log_service()
    etiqueta = f" filtrando '{filtro}'" if filtro else ""
    console.print(f"[dim]siguiendo {name.value}{etiqueta} (Ctrl+C para salir)[/dim]")
    try:
        for line in service.follow(name.value, pattern=filtro):
            console.print(line, markup=False, highlight=False, soft_wrap=True)
    except KeyboardInterrupt:
        raise typer.Exit(0)


@app.command()
def grep(
    pattern: str = typer.Argument(..., help="Texto a buscar: bpm, funcion=deck..."),
    names: _NamesArg = typer.Argument(None, help="Logs a buscar (default: todos)"),
) -> None:
    """Busca un texto en los logs (recorre el archivo completo)."""
    service = build_log_service()
    try:
        hits = service.grep(pattern, names)
    except LogError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2)
    if not hits:
        console.print(f"[dim]sin coincidencias de '{pattern}'[/dim]")
        return
    for log_name, line in hits:
        console.print(f"{log_name} | {line}", markup=False, highlight=False, soft_wrap=True)
    console.print(f"[dim]{len(hits)} coincidencia(s) de '{pattern}'[/dim]")


@app.command()
def funcs() -> None:
    """Funciones con tag de log (para filtrar show/follow/grep)."""
    table = Table(
        title="Funciones en los logs (campo funcion=)",
        header_style="bold",
        show_lines=False,
    )
    table.add_column("Funcion", style="cyan")
    table.add_column("Nivel")
    table.add_column("Que loguea")
    for f in LogService.functions():
        nivel = f.level if f.level == "info" else "debug*"
        table.add_row(f.name, nivel, f.desc)
    console.print(table)
    console.print(
        "[dim]info = siempre visible · debug* = con RUST_LOG=midilink=debug "
        "(arranca con: services start pc1 --debug)[/dim]"
    )
    console.print(
        "[dim]uso: logs show a bpm · logs follow a beat · logs grep funcion=deck[/dim]"
    )


@app.command()
def clear(
    names: _NamesArg = typer.Argument(None, help="Logs a vaciar (default: todos)"),
) -> None:
    """Vacia los logs indicados (o todos)."""
    service = build_log_service()
    try:
        touched = service.clear(names)
    except LogError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2)
    console.print(f"[green]OK[/green] vaciados: {', '.join(touched)}")


@app.command()
def rotate(
    names: _NamesArg = typer.Argument(None, help="Logs a rotar (default: todos)"),
) -> None:
    """Rota (>5 MB -> .1) y vacia los logs indicados (o todos)."""
    service = build_log_service()
    try:
        touched = service.rotate(names)
    except LogError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2)
    console.print(f"[green]OK[/green] rotados: {', '.join(touched)}")
