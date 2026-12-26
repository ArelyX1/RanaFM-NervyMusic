"""Renderizado rico (rich) compartido por todos los comandos."""

from __future__ import annotations

from rich.console import Console
from rich.table import Table

from ar3lyxl.deploy.model import DeployReport
from ar3lyxl.diagnostics.model import CheckResult, Level, StatusReport
from ar3lyxl.logs.model import LogEntry, human_size

console = Console()

_LEVEL_STYLE = {
    Level.ok: ("[green]OK[/green]", ""),
    Level.warn: ("[yellow]WARN[/yellow]", "yellow"),
    Level.fail: ("[red]FAIL[/red]", "red"),
    Level.info: ("[cyan]INFO[/cyan]", "cyan"),
}


def status_table(report: StatusReport) -> Table:
    table = Table(title="Estado del puente", show_lines=False)
    table.add_column("Area", style="bold")
    table.add_column("Detalle")

    procs = "\n".join(report.processes.get("procesos", [])) or "(ninguno)"
    table.add_row("procesos", procs)

    listeners = "\n".join(report.listeners) or "(sin puertos UDP)"
    table.add_row("udp listen", listeners)

    log_lines = "\n".join(
        f"{name}: {size}" + ("" if exists else " (no existe)")
        for name, size, exists in report.logs
    )
    table.add_row("logs /tmp", log_lines)

    ping_lines = "\n".join(
        f"{host}: {'[green]ok[/green]' if ok else '[red]sin respuesta[/red]'}"
        for host, ok in report.ping.items()
    )
    table.add_row("ping", ping_lines)
    return table


def doctor_table(checks: list[CheckResult]) -> Table:
    table = Table(title="Doctor", show_lines=False)
    table.add_column("Check", style="bold")
    table.add_column("Nivel", width=6)
    table.add_column("Detalle")
    table.add_column("Arreglo", overflow="fold")
    for c in checks:
        label, _ = _LEVEL_STYLE[c.level]
        table.add_row(c.name, label, c.message, c.fix or "-")
    return table


def deploy_table(report: DeployReport) -> Table:
    table = Table(title=f"Deploy -> {report.host}", show_lines=False)
    table.add_column("Paso", style="bold")
    table.add_column("Estado", width=6)
    table.add_column("Detalle", overflow="fold")
    for step in report.steps:
        state = "[green]ok[/green]" if step.ok else (
            "[yellow]aviso[/yellow]" if not step.critical else "[red]fallo[/red]"
        )
        table.add_row(step.name, state, step.detail or "-")
    return table


def logs_table(entries: list[LogEntry], max_bytes: int) -> Table:
    table = Table(title="Logs /tmp (tmpfs = RAM)", show_lines=False)
    table.add_column("Nombre", style="bold")
    table.add_column("Archivo")
    table.add_column("Tamano", justify="right")
    table.add_column("Tope", justify="right")
    for e in entries:
        style = ""
        if e.exists and e.size_bytes > max_bytes * 0.8:
            style = "yellow"
        table.add_row(
            e.name,
            str(e.path),
            (f"[{style}]{e.size_human}[/{style}]" if style else e.size_human)
            if e.exists
            else "-",
            human_size(max_bytes),
        )
    return table


def services_table(status: dict[str, dict[str, list[str]]]) -> Table:
    table = Table(title="Servicios", show_lines=False)
    table.add_column("Lado", style="bold")
    table.add_column("Servicio")
    table.add_column("Estado")
    for side, services in status.items():
        for name, matches in services.items():
            if matches:
                detail = "\n".join(matches)
                table.add_row(side, name, f"[green]activo[/green]\n{detail}")
            else:
                table.add_row(side, name, "[dim]detenido[/dim]")
    return table
