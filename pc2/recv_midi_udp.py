#!/usr/bin/env python3
"""Compatibilidad: delega en el paquete ar3lyxl (capacidad `relay`).

Misma interfaz que el script original (INICIAR_PC_B.sh la sigue usando):
    recv_midi_udp.py <puerto_udp> <puerto_midi_destino>

Corre con la python3 de sistema (solo necesita mido + rtmidi), sin venv.
"""
import sys
from pathlib import Path

# El paquete vive en <repo>/src; permite correr sin instalar (python3 de sistema)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ar3lyxl.relay import RelayOptions, build_relay  # noqa: E402
from ar3lyxl.relay.adapters.mido_sink import MidiOpenError  # noqa: E402


def main() -> int:
    if len(sys.argv) < 3:
        print("Uso: recv_midi_udp.py <puerto_udp> <puerto_midi_destino>")
        return 1
    try:
        listen_port = int(sys.argv[1])
    except ValueError:
        print(f"ERR_BIND: puerto UDP no valido: {sys.argv[1]}")
        return 1

    options = RelayOptions(listen_port=listen_port, midi_port=sys.argv[2])
    try:
        service = build_relay(options)
    except OSError as e:
        print(f"ERR_BIND: {e}", flush=True)
        return 1
    except MidiOpenError as e:
        print(f"ERR_OUT: {e}", flush=True)
        return 1

    try:
        service.run()
    except KeyboardInterrupt:
        pass
    finally:
        service.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
