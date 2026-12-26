"""Adaptador: sumidero MIDI via mido (puerto virtual ALSA)."""

from __future__ import annotations


class MidiOpenError(RuntimeError):
    """No se pudo abrir el puerto MIDI de destino."""


class MidoMidiSink:
    """Abre un puerto MIDI de salida y reenvia mensajes crudos."""

    def __init__(self, port_name: str) -> None:
        try:
            import mido
        except ImportError as exc:  # pragma: no cover - dependencia de sistema
            raise MidiOpenError(
                "mido no esta instalado (pip install mido python-rtmidi)"
            ) from exc
        try:
            self._out = mido.open_output(port_name)
        except Exception as exc:
            raise MidiOpenError(str(exc)) from exc
        self.port_name = port_name

    def send(self, raw: bytes) -> str:
        import mido

        # mido lanza ValueError si los bytes no son un mensaje MIDI valido
        msg = mido.Message.from_bytes(raw)
        self._out.send(msg)
        return msg.type

    def close(self) -> None:
        try:
            self._out.close()
        except Exception:
            pass
