"""Raiz de composicion del servicio de tempo."""

from __future__ import annotations

from rana.shared.config import Settings, get_settings
from rana.tempo.adapters.udp_tempo_sink import UdpTempoSink
from rana.tempo.service import TempoService


def build_tempo_service(
    settings: Settings | None = None,
    host: str | None = None,
    port: int | None = None,
) -> TempoService:
    settings = settings or get_settings()
    host = host or settings.require_ctl_host()
    port = port or settings.tempo_port
    return TempoService(
        sink=UdpTempoSink(host, port),
        host=host,
        port=port,
        min_bpm=settings.tempo_min_bpm,
        max_bpm=settings.tempo_max_bpm,
    )
