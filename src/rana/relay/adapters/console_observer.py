"""Adaptador: observador de consola plano (compatibilidad con el CLI legado).

Conserva los mismos mensajes que ``recv_midi_udp.py`` original para que los
logs de ``/tmp/midilink_udp_recv.log`` sigan siendo legibles.
"""

from __future__ import annotations

from rana.relay.model import RelayStats

# Tipo mido -> tag `funcion=` (el mismo que usa midilink en sus logs), para
# que en el follower valgan los mismos filtros: `rana logs grep --note udp`.
_FUNCION_POR_TIPO: dict[str, str] = {
    "note_on": "note",
    "note_off": "note",
    "control_change": "cc",
    "pitchwheel": "pitch",
    "polytouch": "poly",
    "aftertouch": "press",
    "program": "program",
    "sysex": "sysex",
    "clock": "beat",
    "start": "play",
    "stop": "play",
    "quarter_frame": "mtc",
    "songpos": "mtc",
    "song_select": "mtc",
}


class ConsoleObserver:
    def started(self, bind: str, port: int, midi_port: str) -> None:
        print(f"LISTENING UDP :{port} -> {midi_port}", flush=True)

    def progress(self, stats: RelayStats) -> None:
        funcion = _FUNCION_POR_TIPO.get(stats.last_type, "")
        tag = f" funcion={funcion}" if funcion else ""
        print(
            f"[ok] total={stats.total} rate={stats.last_rate:.1f}/s "
            f"last={stats.last_type}{tag} from={stats.last_addr}",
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
