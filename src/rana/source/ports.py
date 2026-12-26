"""Puertos de la fuente de senales."""

from __future__ import annotations

from typing import Protocol


class ControlSender(Protocol):
    """Envia un comando de texto al puerto de control y devuelve la respuesta."""

    def request(self, command: str) -> str: ...
