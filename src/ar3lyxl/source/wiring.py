"""Raiz de composicion del servicio de fuente."""

from __future__ import annotations

from ar3lyxl.shared.config import Settings, get_settings
from ar3lyxl.source.adapters.udp_control import UdpControlSender
from ar3lyxl.source.service import SourceService


def build_source_service(
    settings: Settings | None = None,
    host: str | None = None,
    port: int | None = None,
) -> SourceService:
    settings = settings or get_settings()
    host = host or settings.tempo_host
    port = port or settings.tempo_port
    return SourceService(
        sender=UdpControlSender(host, port, timeout=settings.ctl_timeout),
        host=host,
        port=port,
        min_bpm=settings.tempo_min_bpm,
        max_bpm=settings.tempo_max_bpm,
    )
