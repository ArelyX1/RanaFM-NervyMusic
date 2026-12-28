"""`rana source`: toggle Mixxx <-> manual y emision manual de senales."""

from __future__ import annotations

from typing import Optional

import typer

from rana.cli.rendering import console
from rana.source import SourceError, build_source_service

app = typer.Typer(
    help=(
        "Fuente de las senales: conecta a Mixxx o emite manualmente "
        "(note, note-off, cc, vu, mtc, poly, pitch, press, program, sysex, "
        "raw, play/stop, beat, bpm, deck)"
    ),
    no_args_is_help=True,
)


@app.callback()
def _root(
    ctx: typer.Context,
    host: Optional[str] = typer.Option(
        None, "--host", "-H", help="Host del midilink maestro"
    ),
    port: Optional[int] = typer.Option(
        None, "--port", "-p", help="Puerto de control (9001)"
    ),
) -> None:
    """Opciones comunes: van antes del subcomando (source --port 9011 status)."""
    ctx.obj = {"host": host, "port": port}


def _service(ctx: typer.Context):
    opts = ctx.obj or {}
    return build_source_service(host=opts.get("host"), port=opts.get("port"))


def _exec(ctx: typer.Context, action):
    """Ejecuta una accion del servicio; SourceError -> exit 1."""
    try:
        return action(_service(ctx))
    except SourceError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1)


# ------------------------------------------------------------- toggle
@app.command()
def mixxx(ctx: typer.Context) -> None:
    """Conecta la fuente MIXXX: todo viene de su entrada MIDI."""
    state = _exec(ctx, lambda s: s.set_mixxx())
    console.print(f"[green]OK[/green] fuente {state.describe()}")


@app.command()
def manual(
    ctx: typer.Context,
    funcs: Optional[list[str]] = typer.Argument(
        None, help="Funciones manuales: bpm,play... (vacio = todas)"
    ),
) -> None:
    """Desconecta Mixxx: solo responden los comandos manuales (lista opcional)."""
    state = _exec(ctx, lambda s: s.set_manual(funcs))
    console.print(f"[green]OK[/green] fuente {state.describe()}")


@app.command()
def status(ctx: typer.Context) -> None:
    """Muestra la fuente actual (mixxx o manual y sus funciones)."""
    state = _exec(ctx, lambda s: s.state())
    console.print(f"Fuente: [bold]{state.describe()}[/bold]")


# ----------------------------------------------------------- emision
@app.command()
def play(ctx: typer.Context) -> None:
    """Transporte ON: MIDI Start (0xFA) en todo el puente."""
    _exec(ctx, lambda s: s.play())
    console.print("[green]OK[/green] PLAY")


@app.command()
def stop(ctx: typer.Context) -> None:
    """Transporte OFF: MIDI Stop (0xFC) en todo el puente."""
    _exec(ctx, lambda s: s.stop())
    console.print("[green]OK[/green] STOP")


@app.command()
def beat(ctx: typer.Context) -> None:
    """Avanza la posicion de compas (quantum 4) sin tocar el tempo."""
    _exec(ctx, lambda s: s.beat())
    console.print("[green]OK[/green] BEAT")


@app.command()
def deck(
    ctx: typer.Context,
    deck: int = typer.Argument(..., help="Deck activo 0-15"),
) -> None:
    """Avisa del deck activo (nota 0x30, dato = 100 + deck)."""
    _exec(ctx, lambda s: s.deck(deck))
    console.print(f"[green]OK[/green] DECK {deck}")


@app.command()
def note(
    ctx: typer.Context,
    key: int = typer.Argument(..., help="Nota 0-127"),
    vel: int = typer.Argument(..., help="Velocidad 0-127 (0 = off)"),
    channel: int = typer.Option(0, "--channel", "-c", help="Canal MIDI 0-15"),
) -> None:
    """Emite una nota al puente (hacia las apps del follower y la salida local)."""
    _exec(ctx, lambda s: s.note(key, vel, channel))
    console.print(f"[green]OK[/green] NOTE {key} {vel} canal {channel}")


@app.command()
def cc(
    ctx: typer.Context,
    control: int = typer.Argument(..., help="Control 0-127"),
    value: int = typer.Argument(..., help="Valor 0-127"),
    channel: int = typer.Option(0, "--channel", "-c", help="Canal MIDI 0-15"),
) -> None:
    """Emite un control change (CC) al puente."""
    _exec(ctx, lambda s: s.cc(control, value, channel))
    console.print(f"[green]OK[/green] CC {control}={value} canal {channel}")


@app.command()
def vu(
    ctx: typer.Context,
    key: int = typer.Argument(..., help="Nota VU 0x40-0x6C (64-108)"),
    value: int = typer.Argument(..., help="Nivel 0-127"),
    channel: int = typer.Option(0, "--channel", "-c", help="Canal MIDI 0-15"),
) -> None:
    """Emite un nivel VU como nota (igual que el mapping de Mixxx)."""
    _exec(ctx, lambda s: s.vu(key, value, channel))
    console.print(f"[green]OK[/green] VU {key}={value} canal {channel}")


@app.command()
def mtc(
    ctx: typer.Context,
    timecode: str = typer.Argument(..., help="Posicion hh:mm:ss:ff (25 fps)"),
) -> None:
    """Emite un MTC fullframe (sysex de tiempo) al puente."""
    _exec(ctx, lambda s: s.mtc(timecode))
    console.print(f"[green]OK[/green] MTC {timecode}")


# -------------------------------------------------- todo el MIDI (manual)
@app.command("note-off")
def note_off(
    ctx: typer.Context,
    key: int = typer.Argument(..., help="Nota 0-127"),
    vel: int = typer.Option(64, "--vel", "-v", help="Velocidad de release 0-127"),
    channel: int = typer.Option(0, "--channel", "-c", help="Canal MIDI 0-15"),
) -> None:
    """Apaga una nota (0x80)."""
    _exec(ctx, lambda s: s.note_off(key, vel, channel))
    console.print(f"[green]OK[/green] NOTEOFF {key} {vel} canal {channel}")


@app.command()
def poly(
    ctx: typer.Context,
    key: int = typer.Argument(..., help="Nota 0-127"),
    vel: int = typer.Argument(..., help="Presion 0-127"),
    channel: int = typer.Option(0, "--channel", "-c", help="Canal MIDI 0-15"),
) -> None:
    """Polypressure sobre una nota (0xA0)."""
    _exec(ctx, lambda s: s.poly(key, vel, channel))
    console.print(f"[green]OK[/green] POLY {key}={vel} canal {channel}")


@app.command(
    context_settings={"ignore_unknown_options": True, "allow_extra_args": True}
)
def pitch(
    ctx: typer.Context,
    value: int = typer.Argument(..., help="Pitch bend -8192..8191 (0 = centro)"),
    channel: int = typer.Option(0, "--channel", "-c", help="Canal MIDI 0-15"),
) -> None:
    """Pitch bend al puente (0xE0).

    Acepta negativos sin `--`: `rana source pitch -819 -c 2`.
    """
    if ctx.args:
        console.print(f"[red]Error:[/red] sobran argumentos: {' '.join(ctx.args)}")
        raise typer.Exit(1)
    _exec(ctx, lambda s: s.pitch_bend(value, channel))
    console.print(f"[green]OK[/green] PITCH {value} canal {channel}")


@app.command()
def press(
    ctx: typer.Context,
    value: int = typer.Argument(..., help="Presion 0-127"),
    channel: int = typer.Option(0, "--channel", "-c", help="Canal MIDI 0-15"),
) -> None:
    """Aftertouch de canal / channel pressure (0xD0)."""
    _exec(ctx, lambda s: s.aftertouch(value, channel))
    console.print(f"[green]OK[/green] PRESS {value} canal {channel}")


@app.command()
def program(
    ctx: typer.Context,
    value: int = typer.Argument(..., help="Programa 0-127"),
    channel: int = typer.Option(0, "--channel", "-c", help="Canal MIDI 0-15"),
) -> None:
    """Program change (0xC0)."""
    _exec(ctx, lambda s: s.program(value, channel))
    console.print(f"[green]OK[/green] PROGRAM {value} canal {channel}")


@app.command()
def sysex(
    ctx: typer.Context,
    data: str = typer.Argument(..., help="SysEx en hex: F0 7E 7F 06 01 F7"),
) -> None:
    """SysEx arbitrario al puente (tiene que empezar por F0 y terminar en F7)."""
    _exec(ctx, lambda s: s.sysex(data))
    console.print(f"[green]OK[/green] SYSEX {data}")


@app.command()
def raw(
    ctx: typer.Context,
    data: str = typer.Argument(..., help="Bytes MIDI en hex: '90 3C 64'"),
) -> None:
    """Inyecta bytes MIDI crudos tal cual (modo experto)."""
    _exec(ctx, lambda s: s.raw(data))
    console.print(f"[green]OK[/green] RAW {data}")


@app.command()
def bpm(
    ctx: typer.Context,
    value: float = typer.Argument(..., help="BPM 10-500"),
) -> None:
    """BPM manual en la sesion Link (igual que set-tempo, con confirmacion)."""
    _exec(ctx, lambda s: s.bpm(value))
    console.print(f"[green]OK[/green] BPM {value:g}")
