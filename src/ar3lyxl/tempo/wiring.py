"""Raiz de composicion del servicio de tempo."""

from __future__ import annotations

from ar3lyxl.shared.config import Settings, get_settings
from ar3lyxl.tempo.adapters.udp_tempo_sink import UdpTempoSink
from ar3lyxl.tempo.service import TempoService


def build_tempo_service(
    settings: Settings | None = None,
    host: str | None = None,
    port: int | None = None,
) -> TempoService:
    settings = settings or get_settings()
    host = host or settings.tempo_host
    port = port or settings.tempo_port
    return TempoService(
        sink=UdpTempoSink(host, port),
        host=host,
        port=port,
        min_bpm=settings.tempo_min_bpm,
        max_bpm=settings.tempo_max_bpm,
    )
