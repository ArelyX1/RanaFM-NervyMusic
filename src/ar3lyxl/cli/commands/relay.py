"""`ar3lyxl relay`: UDP -> MIDI en vivo con estado rich."""

from __future__ import annotations

import threading
import time
from typing import Optional

import typer
from rich.live import Live
from rich.panel import Panel
from rich.text import Text

from ar3lyxl.cli.rendering import console
from ar3lyxl.relay import RelayOptions, build_relay
from ar3lyxl.relay.adapters.mido_sink import MidiOpenError
from ar3lyxl.relay.service import NullObserver, RelayService
from ar3lyxl.shared.config import get_settings


def _panel(service: RelayService, opts: RelayOptions) -> Panel:
    s = service.stats
    body = Text()
    body.append("UDP        ", style="bold")
    body.append(f"{opts.bind_host}:{opts.listen_port}\n")
    body.append("MIDI out   ", style="bold")
    body.append(f"{opts.midi_port}\n")
    body.append("Mensajes   ", style="bold")
    body.append(f"{s.total}  (rate {s.last_rate:.1f}/s)\n")
    body.append("Errores    ", style="bold")
    body.append(f"{s.errors}" + (f"  ultimo: {s.last_error}" if s.errors else "") + "\n")
    body.append("Ultimo     ", style="bold")
    body.append(
        f"{s.last_type or '-'} from {s.last_addr or '-'}\n"
        if s.total
        else "-\n"
    )
    body.append("Sin datos  ", style="bold")
    body.append(f"{int(s.idle_seconds)}s")
    return Panel(body, title="[bold]ar3lyxl relay[/bold]  (Ctrl+C para salir)")


def relay(
    port: Optional[int] = typer.Option(
        None, "--port", "-p", help="Puerto UDP de escucha (default: AR3LYXL_RELAY_PORT)"
    ),
    midi_out: Optional[str] = typer.Option(
        None, "--midi-out", "-m", help="Puerto MIDI de salida"
    ),
    bind: Optional[str] = typer.Option(
        None, "--bind", "-b", help="IP local de escucha"
    ),
) -> None:
    """Relaya datagramas UDP de MIDI hacia un puerto MIDI virtual (PC2)."""
    settings = get_settings()
    opts = RelayOptions(
        bind_host=bind or settings.relay_bind,
        listen_port=port or settings.relay_port,
        midi_port=midi_out or settings.relay_midi_port,
    )
    try:
        service = build_relay(opts, observer=NullObserver())
    except OSError as exc:
        console.print(f"[red]ERR_BIND:[/red] {exc}")
        raise typer.Exit(1)
    except MidiOpenError as exc:
        console.print(f"[red]ERR_OUT:[/red] {exc}")
        raise typer.Exit(1)

    stop = threading.Event()
    thread = threading.Thread(target=service.run, args=(stop,), daemon=True)

    try:
        with Live(_panel(service, opts), console=console, refresh_per_second=4) as live:
            thread.start()
            while thread.is_alive():
                live.update(_panel(service, opts))
                time.sleep(0.25)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        thread.join(timeout=3)
        service.close()
    console.print(f"[dim]relay detenido: {service.stats.total} mensajes[/dim]")
