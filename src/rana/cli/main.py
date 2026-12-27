"""Punto de entrada de la CLI: `rana` (o `python -m rana`)."""

from __future__ import annotations

import typer

from rana.cli.commands import deploy as deploy_cmd
from rana.cli.commands import doctor as doctor_cmd
from rana.cli.commands import logs as logs_cmd
from rana.cli.commands import relay as relay_cmd
from rana.cli.commands import services as services_cmd
from rana.cli.commands import source as source_cmd
from rana.cli.commands import status as status_cmd
from rana.cli.commands import tempo as tempo_cmd
from rana.cli.rendering import console
from rana.shared.config import ConfigError
from rana.shared.logging import setup_logging

app = typer.Typer(
    name="rana",
    help=(
        "Puente Mixxx -> Ableton Link -> MIDI (PC1 maestro / N followers).\n\n"
        "relay, set-tempo, source, services, logs, deploy, status, doctor"
    ),
    no_args_is_help=True,
    add_completion=False,
)


@app.callback()
def _main(
    verbose: bool = typer.Option(
        False, "--verbose", "-v", help="Logs con detalle DEBUG"
    ),
) -> None:
    """CLI de RanaFM-NervyMusic (rana)."""
    setup_logging(verbose)


# Comandos simples -------------------------------------------------------
app.command("relay")(relay_cmd.relay)
app.command("set-tempo")(tempo_cmd.set_tempo)
app.command("tempo")(tempo_cmd.set_tempo)  # alias corto
app.command("deploy")(deploy_cmd.deploy)
app.command("status")(status_cmd.status)
app.command("doctor")(doctor_cmd.doctor)

# Grupos -----------------------------------------------------------------
app.add_typer(services_cmd.app, name="services")
app.add_typer(logs_cmd.app, name="logs")
app.add_typer(source_cmd.app, name="source")


def run() -> None:
    """Punto de entrada de la CLI (``rana`` y ``python -m rana``).

    Convierte un ``ConfigError`` (falta de ``.env`` / ``RANAFM_*``) en un
    mensaje claro con el arreglo, en vez de un traceback.
    """
    try:
        app()
    except ConfigError as exc:
        console.print(f"[red]Config:[/red] {exc}")
        raise SystemExit(2) from None


if __name__ == "__main__":
    run()
