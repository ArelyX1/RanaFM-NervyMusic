"""Adaptador: comandos de control por UDP al puerto 9001 de midilink.

Todos los comandos (salvo el numero suelto legacy de SETTEMPO) esperan la
respuesta ``OK ...``/``ERR ...`` del maestro.
"""

from __future__ import annotations

import socket


class ControlNoReply(OSError):
    """El maestro no respondio dentro del timeout."""


class UdpControlSender:
    """Envia comandos de texto y espera la respuesta."""

    def __init__(self, host: str, port: int, timeout: float = 2.0) -> None:
        self._host = host
        self._port = port
        self._timeout = timeout
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.settimeout(timeout)

    @property
    def target(self) -> tuple[str, int]:
        return (self._host, self._port)

    def request(self, command: str) -> str:
        self._sock.sendto(command.encode("ascii"), (self._host, self._port))
        try:
            reply, _ = self._sock.recvfrom(1024)
        except socket.timeout as e:
            raise ControlNoReply(
                f"sin respuesta de {self._host}:{self._port}"
            ) from e
        return reply.decode("utf-8", errors="replace").strip()

    def close(self) -> None:
        try:
            self._sock.close()
        except OSError:
            pass
