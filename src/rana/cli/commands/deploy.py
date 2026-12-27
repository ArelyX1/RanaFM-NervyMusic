"""`rana deploy`: copia el repo completo a un follower (sshpass/scp)."""

from __future__ import annotations

from typing import Optional

import typer

from rana.cli.rendering import console, deploy_table
from rana.deploy import DeployError, build_deploy_service
from rana.shared.config import get_settings


def deploy(
    host: Optional[str] = typer.Option(
        None, "--host", "-H", help="Host del follower (default: RANAFM_DEPLOY_HOSTS[0])"
    ),
    no_setup_venv: bool = typer.Option(
        False, "--no-setup-venv", help="No preparar el venv remoto"
    ),
) -> None:
    """Copia este repo a un follower y deja la CLI `rana` instalada alli."""
    settings = get_settings()
    service = build_deploy_service(settings)
    try:
        report = service.deploy(host=host, setup_venv=not no_setup_venv)
    except DeployError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2)
    console.print(deploy_table(report))
    if report.ok:
        warn = [s for s in report.steps if not s.ok]
        if warn:
            console.print(
                f"[yellow]AVISO:[/yellow] repo copiado, pero {warn[0].name} fallo "
                f"({warn[0].detail})"
            )
        else:
            console.print(f"[green]OK[/green] repo desplegado en {report.host}")
    else:
        console.print("[red]DEPLOY FALLIDO[/red]")
        raise typer.Exit(1)
