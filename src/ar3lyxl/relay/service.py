"""Servicio de relay: UDP -> MIDI con la cadencia de informes ya probada.

Migrado de ``pc2/recv_midi_udp.py``:
- reporte de progreso cada 10 s (total, rate, ultimo mensaje),
- heartbeat idle cada 30 s para distinguir silencio de colgado,
- errores de parseo rate-limitados a 5 s,
- sin impresion por mensaje (a cientos de msg/s el log de /tmp = RAM).
"""

from __future__ import annotations

import threading
from time import monotonic

from ar3lyxl.relay.model import RelayOptions, RelayStats
from ar3lyxl.relay.ports import DatagramSource, MidiSink, RelayObserver

PROGRESS_INTERVAL = 10.0
IDLE_INTERVAL = 30.0
ERROR_INTERVAL = 5.0
RECEIVE_TIMEOUT = 1.0


class NullObserver:
    """Observer sin salida (para uso desde codigo sin logs)."""

    def started(self, bind: str, port: int, midi_port: str) -> None:
        pass

    def progress(self, stats: RelayStats) -> None:
        pass

    def idle(self, stats: RelayStats) -> None:
        pass

    def parse_error(self, error: Exception, stats: RelayStats, raw_len: int) -> None:
        pass

    def stopped(self, stats: RelayStats) -> None:
        pass


class RelayService:
    """Orquesta source -> sink con observacion y estadisticas."""

    def __init__(
        self,
        source: DatagramSource,
        sink: MidiSink,
        observer: RelayObserver | None = None,
        options: RelayOptions | None = None,
    ) -> None:
        self._source = source
        self._sink = sink
        self._observer: RelayObserver = observer or NullObserver()
        self.options = options or RelayOptions()
        self.stats = RelayStats()

    def run(self, stop: threading.Event | None = None) -> RelayStats:
        """Bucle principal; corta con ``stop.set()`` o Ctrl+C."""
        stop = stop or threading.Event()
        stats = self.stats
        self._observer.started(
            self.options.bind_host, self.options.listen_port, self.options.midi_port
        )

        last_progress = monotonic()
        last_progress_total = 0
        last_idle = monotonic()
        last_error = 0.0

        try:
            while not stop.is_set():
                try:
                    item = self._source.receive(timeout=RECEIVE_TIMEOUT)
                except OSError as exc:
                    now = monotonic()
                    if now - last_error >= ERROR_INTERVAL:
                        last_error = now
                        stats.receive_errors += 1
                        stats.last_error = str(exc)
                        self._observer.parse_error(exc, stats, 0)
                    continue

                now = monotonic()
                if item is None:
                    if now - last_idle >= IDLE_INTERVAL:
                        last_idle = now
                        self._observer.idle(stats)
                    continue

                raw, addr = item
                if not raw:
                    continue

                try:
                    msg_type = self._sink.send(raw)
                except Exception as exc:  # parseo o fallo de envio MIDI
                    stats.errors += 1
                    stats.last_error = str(exc)
                    if now - last_error >= ERROR_INTERVAL:
                        last_error = now
                        self._observer.parse_error(exc, stats, len(raw))
                    continue

                stats.total += 1
                stats.last_type = msg_type
                stats.last_addr = addr
                stats.last_data_at = now
                last_idle = now

                if now - last_progress >= PROGRESS_INTERVAL:
                    rate = (stats.total - last_progress_total) / (
                        now - last_progress
                    )
                    stats.last_rate = rate
                    last_progress = now
                    last_progress_total = stats.total
                    self._observer.progress(stats)
        finally:
            self._observer.stopped(stats)
        return stats

    def close(self) -> None:
        self._sink.close()
        self._source.close()
