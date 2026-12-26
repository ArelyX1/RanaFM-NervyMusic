"""Adaptador: origen de datagramas UDP (socket stdlib)."""

from __future__ import annotations

import socket


class UdpDatagramSource:
    """Escucha datagramas UDP; ``receive`` devuelve None en timeout."""

    def __init__(self, bind_host: str, port: int, bufsize: int = 4096) -> None:
        self._bufsize = bufsize
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        # Lanza OSError (ERR_BIND) si el puerto esta ocupado
        sock.bind((bind_host, port))
        sock.settimeout(1.0)
        self._sock = sock

    def receive(self, timeout: float) -> tuple[bytes, str] | None:
        self._sock.settimeout(timeout)
        try:
            data, addr = self._sock.recvfrom(self._bufsize)
        except socket.timeout:
            return None
        return data, addr[0]

    def close(self) -> None:
        try:
            self._sock.close()
        except OSError:
            pass
