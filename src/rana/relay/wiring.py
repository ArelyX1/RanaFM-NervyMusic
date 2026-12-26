"""Raiz de composicion del relay: une puertos con sus adaptadores concretos."""

from __future__ import annotations

from rana.relay.adapters.console_observer import ConsoleObserver
from rana.relay.adapters.mido_sink import MidoMidiSink
from rana.relay.adapters.udp_receiver import UdpDatagramSource
from rana.relay.model import RelayOptions
from rana.relay.ports import RelayObserver
from rana.relay.service import RelayService


def build_relay(
    options: RelayOptions | None = None,
    observer: RelayObserver | None = None,
) -> RelayService:
    """Construye el relay con sus adaptadores por defecto.

    Lanza ``OSError`` si no puede bindear el puerto UDP y ``MidiOpenError``
    si no puede abrir el puerto MIDI.
    """
    options = options or RelayOptions()
    source = UdpDatagramSource(options.bind_host, options.listen_port)
    try:
        sink = MidoMidiSink(options.midi_port)
    except Exception:
        source.close()
        raise
    return RelayService(
        source=source,
        sink=sink,
        observer=observer or ConsoleObserver(),
        options=options,
    )
