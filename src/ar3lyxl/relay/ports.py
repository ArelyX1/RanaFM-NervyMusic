"""Puertos (interfaces) del relay: lo que el nucleo necesita y nada mas."""

from __future__ import annotations

from typing import Protocol

from ar3lyxl.relay.model import RelayStats


class DatagramSource(Protocol):
    """Origen de datagramas MIDI (UDP)."""

    def receive(self, timeout: float) -> tuple[bytes, str] | None:
        """Devuelve (datos, origen) o None si expira el timeout."""
        ...

    def close(self) -> None: ...


class MidiSink(Protocol):
    """Destino MIDI (puerto virtual ALSA)."""

    def send(self, raw: bytes) -> str:
        """Envia un mensaje MIDI crudo; devuelve su tipo ('note_on', 'sysex'...)."""
        ...

    def close(self) -> None: ...


class RelayObserver(Protocol):
    """Escucha los eventos del relay para renderizarlos (CLI rica o print plano)."""

    def started(self, bind: str, port: int, midi_port: str) -> None: ...

    def progress(self, stats: RelayStats) -> None: ...

    def idle(self, stats: RelayStats) -> None: ...

    def parse_error(self, error: Exception, stats: RelayStats, raw_len: int) -> None: ...

    def stopped(self, stats: RelayStats) -> None: ...
