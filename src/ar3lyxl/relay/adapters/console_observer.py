"""Adaptador: observador de consola plano (compatibilidad con el CLI legado).

Conserva los mismos mensajes que ``recv_midi_udp.py`` original para que los
logs de ``/tmp/midilink_udp_recv.log`` sigan siendo legibles.
"""

from __future__ import annotations

from ar3lyxl.relay.model import RelayStats


class ConsoleObserver:
    def started(self, bind: str, port: int, midi_port: str) -> None:
        print(f"LISTENING UDP :{port} -> {midi_port}", flush=True)

    def progress(self, stats: RelayStats) -> None:
        print(
            f"[ok] total={stats.total} rate={stats.last_rate:.1f}/s "
            f"last={stats.last_type} from={stats.last_addr}",
            flush=True,
        )

    def idle(self, stats: RelayStats) -> None:
        print(
            f"[idle] total={stats.total} sin datos hace {int(stats.idle_seconds)}s",
            flush=True,
        )

    def parse_error(self, error: Exception, stats: RelayStats, raw_len: int) -> None:
        print(f"ERR_PARSE len={raw_len}: {error}", flush=True)

    def stopped(self, stats: RelayStats) -> None:
        print(f"[stop] total={stats.total} errors={stats.errors}", flush=True)
