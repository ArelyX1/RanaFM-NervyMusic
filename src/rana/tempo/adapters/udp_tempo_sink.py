"""Adaptador: envio del BPM por UDP de control (puerto 9001 de midilink)."""

from __future__ import annotations

import socket


class UdpTempoSink:
    """Manda el BPM como texto plano, igual que ``general/SETTEMPO.sh`` (nc -u)."""

    def __init__(self, host: str, port: int) -> None:
        self._host = host
        self._port = port
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send_tempo(self, bpm: float) -> None:
        payload = f"{bpm:g}".encode("ascii")
        self._sock.sendto(payload, (self._host, self._port))

    def close(self) -> None:
        try:
            self._sock.close()
        except OSError:
            pass
