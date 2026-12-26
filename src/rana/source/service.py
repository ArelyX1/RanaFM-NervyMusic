"""Servicio de fuente: toggle Mixxx <-> manual y emision manual de MIDI.

No depende de Mixxx ni de la CLI: cualquier codigo puede importarlo
(``build_source_service``) y emitir senales al puente mientras el maestro
corra en PC1.
"""

from __future__ import annotations

import re
from typing import Iterable

from rana.source.adapters.udp_control import ControlNoReply
from rana.source.model import Function, SourceState, parse_functions
from rana.source.ports import ControlSender

# Notas reservadas del protocolo del puente: tienen comando propio.
_PROTOCOL_KEYS = {0x30, 0x32, 0x34, 0x36, 0x37, 0x38}
_MTC_RE = re.compile(r"^(\d{1,2}):(\d{2}):(\d{2}):(\d{2})$")


class SourceError(RuntimeError):
    """Comando rechazado: gate de fuente, validacion o sin respuesta."""


def _parse_hex(spec: str, label: str) -> bytes:
    """``"F0 7E F7"`` / ``"f07ef7"`` / ``"F0:7E:F7"`` -> bytes.

    Validacion local para no gastar una ida/vuelta UDP con basura: longitud
    par, digitos hexadecimales y tope de 240 bytes (el buffer de control).
    """
    clean = re.sub(r"[\s:\-]", "", spec)
    if not clean:
        raise SourceError(f"{label}: hex vacio")
    if len(clean) % 2:
        raise SourceError(f"{label}: longitud impar ('{spec}')")
    if len(clean) > 480:
        raise SourceError(f"{label}: demasiado largo (max 240 bytes)")
    try:
        return bytes.fromhex(clean)
    except ValueError:
        raise SourceError(f"{label}: hex invalido ('{spec}')") from None


class SourceService:
    """Emite comandos al maestro y controla la fuente de senales."""

    def __init__(
        self,
        sender: ControlSender,
        host: str,
        port: int,
        min_bpm: float = 10.0,
        max_bpm: float = 500.0,
    ) -> None:
        self._sender = sender
        self.host = host
        self.port = port
        self.min_bpm = min_bpm
        self.max_bpm = max_bpm

    # ------------------------------------------------------------- toggle
    def state(self) -> SourceState:
        """Fuente actual (``SOURCE?``)."""
        return self._parse_state(self._request("SOURCE?"))

    def set_mixxx(self) -> SourceState:
        """Conecta todo a la entrada MIDI de Mixxx."""
        return self._parse_state(self._request("SOURCE mixxx"))

    def set_manual(
        self, funcs: "Iterable[str] | str | None" = None
    ) -> SourceState:
        """Desconecta Mixxx: solo responden los comandos manuales.

        Sin lista -> todas las funciones (``all``). Con lista
        (``"bpm,play"``) solo esas quedan en manual; el resto sigue
        viniendo de Mixxx.
        """
        try:
            parsed = parse_functions(funcs)
        except ValueError as exc:
            raise SourceError(str(exc)) from None
        if funcs is None or parsed == frozenset(Function):
            reply = self._request("SOURCE manual")
        else:
            names = ",".join(sorted(f.value for f in parsed))
            reply = self._request(f"SOURCE manual {names}")
        return self._parse_state(reply)

    # ----------------------------------------------------------- emision
    def play(self) -> None:
        """Transporte ON: MIDI Start (0xFA) en todo el puente."""
        self._send("PLAY")

    def stop(self) -> None:
        """Transporte OFF: MIDI Stop (0xFC) en todo el puente."""
        self._send("STOP")

    def beat(self) -> None:
        """Avanza la posicion de compas (quantum 4) sin tocar el tempo."""
        self._send("BEAT")

    def deck(self, deck: int) -> None:
        """Avisa del deck activo (nota 0x30, dato = 100 + deck)."""
        self._int_range(deck, 0, 15, "deck")
        self._send(f"DECK {deck}")

    def note(self, key: int, vel: int, channel: int = 0) -> None:
        """Nota hacia el puente (vel 0 = note-off)."""
        self._int_range(key, 0, 127, "key")
        self._int_range(vel, 0, 127, "vel")
        self._int_range(channel, 0, 15, "canal")
        self._require_free_key(key)
        suffix = f" {channel}" if channel else ""
        self._send(f"NOTE {key} {vel}{suffix}")

    def cc(self, control: int, value: int, channel: int = 0) -> None:
        """Control change (CC) hacia el puente."""
        self._int_range(control, 0, 127, "control")
        self._int_range(value, 0, 127, "valor")
        self._int_range(channel, 0, 15, "canal")
        suffix = f" {channel}" if channel else ""
        self._send(f"CC {control} {value}{suffix}")

    def vu(self, key: int, value: int, channel: int = 0) -> None:
        """Valor VU como nota 0x40-0x6C (igual que el mapping de Mixxx)."""
        self._int_range(value, 0, 127, "valor")
        self._int_range(channel, 0, 15, "canal")
        if not 0x40 <= key <= 0x6C:
            raise SourceError(f"VU: key {key} fuera de 0x40-0x6C")
        suffix = f" {channel}" if channel else ""
        self._send(f"VU {key} {value}{suffix}")

    def mtc(self, timecode: str) -> None:
        """MTC fullframe ``hh:mm:ss:ff`` (25 fps, como el mapping)."""
        m = _MTC_RE.match(timecode.strip())
        if not m:
            raise SourceError(
                f"MTC invalido: '{timecode}' (uso: hh:mm:ss:ff, ej. 00:01:23:04)"
            )
        hr, mn, ss, fr = (int(g) for g in m.groups())
        if hr > 23 or mn > 59 or ss > 59 or fr > 29:
            raise SourceError(f"MTC fuera de rango: '{timecode}'")
        self._send(f"MTC {hr:02d}:{mn:02d}:{ss:02d}:{fr:02d}")

    # ------------------------------------------------- todo el MIDI (manual)
    def note_off(self, key: int, vel: int = 64, channel: int = 0) -> None:
        """Nota apagada (0x80) hacia el puente."""
        self._int_range(key, 0, 127, "key")
        self._int_range(vel, 0, 127, "vel")
        self._int_range(channel, 0, 15, "canal")
        self._require_free_key(key)
        suffix = f" {channel}" if channel else ""
        self._send(f"NOTEOFF {key} {vel}{suffix}")

    def poly(self, key: int, vel: int, channel: int = 0) -> None:
        """Polypressure (0xA0) sobre una nota."""
        self._int_range(key, 0, 127, "key")
        self._int_range(vel, 0, 127, "vel")
        self._int_range(channel, 0, 15, "canal")
        self._require_free_key(key)
        suffix = f" {channel}" if channel else ""
        self._send(f"POLY {key} {vel}{suffix}")

    def pitch_bend(self, value: int, channel: int = 0) -> None:
        """Pitch bend -8192..8191 (0 = centro)."""
        self._int_range(value, -8192, 8191, "pitch")
        self._int_range(channel, 0, 15, "canal")
        suffix = f" {channel}" if channel else ""
        self._send(f"PITCH {value}{suffix}")

    def aftertouch(self, value: int, channel: int = 0) -> None:
        """Channel pressure / aftertouch de canal (0xD0)."""
        self._int_range(value, 0, 127, "valor")
        self._int_range(channel, 0, 15, "canal")
        suffix = f" {channel}" if channel else ""
        self._send(f"PRESS {value}{suffix}")

    def program(self, program: int, channel: int = 0) -> None:
        """Program change (0xC0)."""
        self._int_range(program, 0, 127, "programa")
        self._int_range(channel, 0, 15, "canal")
        suffix = f" {channel}" if channel else ""
        self._send(f"PROGRAM {program}{suffix}")

    def sysex(self, data: str) -> None:
        """SysEx arbitrario en hex: ``F0 7E 7F 06 01 F7`` (o ``f07e7f0601f7``)."""
        raw = _parse_hex(data, "sysex")
        if raw[0] != 0xF0 or raw[-1] != 0xF7:
            raise SourceError("sysex debe empezar por F0 y terminar en F7")
        self._send(f"SYSEX {raw.hex()}")

    def raw(self, data: str) -> None:
        """Bytes MIDI crudos en hex (modo experto): ``90 3C 64``, ``E0 00 40``...

        El maestro los reenvia por UDP a los followers, los adapta a Link y
        los re-emite en la salida local (salvo las notas reservadas).
        """
        raw = _parse_hex(data, "raw")
        self._send(f"RAW {raw.hex()}")

    def bpm(self, value: float) -> None:
        """BPM manual en la sesion Link (siempre disponible, como SETTEMPO)."""
        if not (self.min_bpm <= value <= self.max_bpm):
            raise SourceError(
                f"BPM {value} fuera de rango "
                f"({self.min_bpm:g}-{self.max_bpm:g})"
            )
        self._send(f"BPM {value:g}")

    # ----------------------------------------------------------- helpers
    def _send(self, command: str) -> None:
        """Envia un comando y exige respuesta OK."""
        self._request(command)

    def _request(self, command: str) -> str:
        try:
            reply = self._sender.request(command)
        except ControlNoReply as exc:
            raise SourceError(
                f"{exc} (¿esta corriendo el maestro? "
                "'rana services start pc1')"
            ) from None
        if reply.startswith("OK"):
            return reply[2:].strip()
        raise SourceError(reply or "respuesta vacia")

    @staticmethod
    def _parse_state(reply: str) -> SourceState:
        try:
            return SourceState.parse(reply)
        except ValueError as exc:
            raise SourceError(str(exc)) from None

    @staticmethod
    def _require_free_key(key: int) -> None:
        """Las notas reservadas del protocolo tienen comando propio."""
        if key in _PROTOCOL_KEYS:
            raise SourceError(
                f"key 0x{key:02X} reservada del protocolo "
                "(usa play/stop, beat, bpm o deck)"
            )

    @staticmethod
    def _int_range(value: int, lo: int, hi: int, name: str) -> None:
        if not isinstance(value, int) or not (lo <= value <= hi):
            raise SourceError(f"{name} fuera de rango {lo}-{hi}: {value!r}")
