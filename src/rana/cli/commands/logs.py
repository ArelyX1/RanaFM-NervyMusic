"""`rana logs`: listar, ver, seguir, limpiar y rotar los logs de /tmp."""

from __future__ import annotations

from typing import Optional

import typer

from rana.cli.rendering import console, logs_table
from rana.logs import LogError, LogName, LogService, build_log_service
from rana.logs.model import matches
from rana.shared.config import get_settings
from rich.table import Table

app = typer.Typer(help="Logs del puente en /tmp (tmpfs: siempre con tope 5 MB)")

_NamesArg = Optional[list[str]]

# Nombres validos de log (para poder tratar el 1er argumento de
# `logs follow` como nombre o como filtro segun lo que se escriba).
_LOG_NAMES: tuple[str, ...] = tuple(n.value for n in LogName)

# Funciones con tag `funcion=` en los logs: cada una es un flag --funcion
# en show/follow/grep (`logs follow --note`, `logs show a --bpm --deck`).
_FUNCS: tuple[str, ...] = tuple(f.name for f in LogService.functions())


def _flag(func: str) -> bool:
    """Default del flag ``--<funcion>`` para la firma de typer."""
    return typer.Option(
        False, f"--{func}", help=f"lineas con funcion={func} (ver logs funcs)"
    )


def _flags(locs: dict) -> Optional[list[str]]:
    """Patrones ``funcion=X`` de los flags activados en la funcion (OR)."""
    on = [n for n in _FUNCS if locs.get(n)]
    return [f"funcion={n}" for n in on] if on else None


def _patron_txt(patron: str | list[str]) -> str:
    return patron if isinstance(patron, str) else " | ".join(patron)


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
    name: str = typer.Argument(..., help="Log a mostrar: a | b | udp"),
    filtro: Optional[str] = typer.Argument(
        None, help="Texto libre a filtrar (se combina con los flags --funcion)"
    ),
    lines: int = typer.Option(50, "--lines", "-n", help="Lineas a mostrar"),
    fuente: bool = _flag("fuente"),
    bpm: bool = _flag("bpm"),
    play: bool = _flag("play"),
    deck: bool = _flag("deck"),
    beat: bool = _flag("beat"),
    note: bool = _flag("note"),
    cc: bool = _flag("cc"),
    vu: bool = _flag("vu"),
    mtc: bool = _flag("mtc"),
    sysex: bool = _flag("sysex"),
    poly: bool = _flag("poly"),
    pitch: bool = _flag("pitch"),
    press: bool = _flag("press"),
    program: bool = _flag("program"),
    raw: bool = _flag("raw"),
) -> None:
    """Ultimas lineas de un log (filtros: logs show a --note --cc)."""
    service = build_log_service()
    flags = _flags(locals())
    patron = flags if flags else filtro
    extra = filtro if flags else None
    if name not in _LOG_NAMES:
        console.print(
            f"[red]Error:[/red] log '{name}' no valido "
            f"(usa: {', '.join(_LOG_NAMES)})"
        )
        raise typer.Exit(2)
    if not service.existing() or name not in service.existing():
        _log_no_existe(service, name, patron)
        raise typer.Exit(1)
    content = service.tail(name, max_lines=lines, pattern=patron)
    if extra:
        content = [ln for ln in content if matches(ln, extra)][-lines:]
    if not content:
        if patron:
            console.print(
                f"[dim]sin coincidencias de '{_patron_txt(patron)}' en {name}[/dim]"
            )
            _pista_otros_logs(service, _patron_txt(patron), skip=name)
        else:
            console.print(f"[dim]log {name} vacio[/dim]")
        return
    for line in content:
        # markup=False: los logs contienen [ok], [idle]... que rich parsearia
        # soft_wrap: no partir lineas largas (copia/pipe limpio)
        console.print(line, markup=False, highlight=False, soft_wrap=True)


def _log_no_existe(
    service: LogService, name: str, filtro: str | list[str] | None
) -> None:
    """Aviso claro: en el follower no existe el log `a` (es del maestro, PC1)."""
    disponibles = service.existing()
    disp = ", ".join(disponibles) if disponibles else "ninguno (arranca los servicios)"
    console.print(f"[dim]log {name} no existe en esta PC (disponibles: {disp})[/dim]")
    if filtro:
        _pista_otros_logs(service, filtro, skip=name)


def _pista_otros_logs(
    service: LogService, filtro: str | list[str], skip: str
) -> None:
    """Si el filtro no esta en este log, dice en cual si esta."""
    otros = [n for n in service.existing() if n != skip]
    if not otros:
        return
    hits = service.grep(filtro, otros)
    if not hits:
        return
    por_log: dict[str, int] = {}
    for log_name, _line in hits:
        por_log[log_name] = por_log.get(log_name, 0) + 1
    txt = _patron_txt(filtro)
    pista = " · ".join(
        f"logs show {k} {txt} ({v})" for k, v in sorted(por_log.items())
    )
    console.print(f"[dim]pero si hay en: {pista}[/dim]")


def _follow_many(
    service: LogService,
    names: list[str],
    patron: str | list[str] | None,
    extra: str | None = None,
):
    """Lineas nuevas de varios logs a la vez (uno por hilo, cola unica).

    ``patron`` va al servicio (texto o lista OR de flags); ``extra`` es un
    filtro adicional en AND, aplicado aqui.
    """
    import queue
    import threading

    q: "queue.Queue[tuple[str, str]]" = queue.Queue()
    stop = threading.Event()

    def pump(n: str) -> None:
        try:
            for line in service.follow(n, pattern=patron):
                if stop.is_set():
                    return
                if extra is not None and not matches(line, extra):
                    continue
                q.put((n, line))
        except Exception:  # log rotado/borrado mientras se seguia
            return

    threads = [
        threading.Thread(target=pump, args=(n,), daemon=True) for n in names
    ]
    for t in threads:
        t.start()
    try:
        while True:
            try:
                yield q.get(timeout=0.5)
            except queue.Empty:
                continue
    finally:
        stop.set()


@app.command()
def follow(
    name: Optional[str] = typer.Argument(
        None,
        help="Log a seguir: a | b | udp (sin argumento = todos los de esta PC)",
    ),
    filtro: Optional[str] = typer.Argument(
        None, help="Texto libre a filtrar (se combina con los flags --funcion)"
    ),
    history: int = typer.Option(
        10,
        "--history",
        "-H",
        help="Lineas previas a mostrar antes de seguir en vivo (0 = ninguna)",
    ),
    fuente: bool = _flag("fuente"),
    bpm: bool = _flag("bpm"),
    play: bool = _flag("play"),
    deck: bool = _flag("deck"),
    beat: bool = _flag("beat"),
    note: bool = _flag("note"),
    cc: bool = _flag("cc"),
    vu: bool = _flag("vu"),
    mtc: bool = _flag("mtc"),
    sysex: bool = _flag("sysex"),
    poly: bool = _flag("poly"),
    pitch: bool = _flag("pitch"),
    press: bool = _flag("press"),
    program: bool = _flag("program"),
    raw: bool = _flag("raw"),
) -> None:
    """Sigue logs en vivo hasta Ctrl+C; con filtro, solo esa funcion.

    `rana logs follow note` (sin log) sigue TODOS los logs de esta PC
    filtrando por 'note'. Con flags: `rana logs follow --note --cc`
    (o `rana logs follow a --bpm` para un solo log).
    """
    service = build_log_service()
    flags = _flags(locals())
    # Patron para el servicio (OR de flags o texto libre) y filtro extra.
    patron: str | list[str] | None = flags if flags else filtro
    extra = filtro if flags else None
    # `logs follow note`: el primer argumento no es un log -> es el filtro.
    if name is not None and name not in _LOG_NAMES:
        if filtro is not None:
            console.print(
                f"[red]Error:[/red] '{name}' no es un log "
                f"(validos: {', '.join(_LOG_NAMES)})"
            )
            raise typer.Exit(2)
        if flags:
            # `logs follow nota --cc`: el texto libre queda como filtro extra.
            extra = name
            name = None
        else:
            patron, extra, name = name, None, None

    if name is not None:
        if name not in service.existing():
            _log_no_existe(service, name, patron)
            raise typer.Exit(1)
        nombres = [name]
    else:
        nombres = service.existing()
        if not nombres:
            console.print(
                "[dim]no hay logs en esta PC "
                "(arranca los servicios: rana services start pc1|pc2)[/dim]"
            )
            raise typer.Exit(1)

    etiqueta = f" filtrando '{_patron_txt(patron)}'" if patron else ""
    varios = len(nombres) > 1
    console.print(
        f"[dim]siguiendo {', '.join(nombres)}{etiqueta} (Ctrl+C para salir)[/dim]"
    )

    # Historial: lo ultimo que ya esta en los logs, ordenado en el tiempo.
    if history > 0:
        previas: list[tuple[str, str]] = []
        for n in nombres:
            for ln in service.tail(n, max_lines=history, pattern=patron):
                if extra is None or matches(ln, extra):
                    previas.append((n, ln))
        previas.sort(key=lambda t: t[1] if t[1][:4].isdigit() else "\uffff")
        for n, ln in previas:
            _print_follow_line(n, ln, varios)
        if previas:
            console.print("[dim]--- en vivo ---[/dim]")

    gen = _follow_many(service, nombres, patron, extra)
    try:
        for n, ln in gen:
            _print_follow_line(n, ln, varios)
    except KeyboardInterrupt:
        raise typer.Exit(0)
    finally:
        gen.close()


def _print_follow_line(name: str, line: str, prefijo: bool) -> None:
    text = f"{name} | {line}" if prefijo else line
    console.print(text, markup=False, highlight=False, soft_wrap=True)


@app.command()
def grep(
    pattern: Optional[str] = typer.Argument(
        None, help="Texto a buscar: bpm, funcion=deck... (o usa flags --funcion)"
    ),
    names: _NamesArg = typer.Argument(None, help="Logs a buscar (default: todos)"),
    fuente: bool = _flag("fuente"),
    bpm: bool = _flag("bpm"),
    play: bool = _flag("play"),
    deck: bool = _flag("deck"),
    beat: bool = _flag("beat"),
    note: bool = _flag("note"),
    cc: bool = _flag("cc"),
    vu: bool = _flag("vu"),
    mtc: bool = _flag("mtc"),
    sysex: bool = _flag("sysex"),
    poly: bool = _flag("poly"),
    pitch: bool = _flag("pitch"),
    press: bool = _flag("press"),
    program: bool = _flag("program"),
    raw: bool = _flag("raw"),
) -> None:
    """Busca un texto en los logs (recorre el archivo completo).

    Con flags busca por funcion: `rana logs grep --note --cc` (OR).
    """
    service = build_log_service()
    flags = _flags(locals())
    # `logs grep --note b`: sin flags el 1er arg es el texto; con flags,
    # si es nombre de log pasa a ser el log a buscar.
    if flags and pattern is not None and pattern in _LOG_NAMES:
        names = [pattern, *(names or [])]
        pattern = None
    patron: str | list[str] | None = flags if flags else pattern
    if patron is None or (isinstance(patron, str) and not patron.strip()):
        console.print(
            "[dim]uso: logs grep note · logs grep --note --cc "
            "· logs grep funcion=deck b[/dim]"
        )
        raise typer.Exit(2)
    extra = pattern if flags else None
    try:
        hits = service.grep(patron, names)
    except LogError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2)
    if extra:
        hits = [(n, ln) for n, ln in hits if matches(ln, extra)]
    if not hits:
        console.print(
            f"[dim]sin coincidencias de '{_patron_txt(patron)}'[/dim]"
        )
        return
    for log_name, line in hits:
        console.print(f"{log_name} | {line}", markup=False, highlight=False, soft_wrap=True)
    console.print(
        f"[dim]{len(hits)} coincidencia(s) de '{_patron_txt(patron)}'[/dim]"
    )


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
        "[dim]cada funcion es un flag: logs follow --note --cc · "
        "logs show a --bpm · logs grep --vu[/dim]"
    )
    console.print(
        "[dim]los de alta frecuencia (note, vu, mtc, beat...) se loguean "
        "max 1 linea/seg por tag[/dim]"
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
