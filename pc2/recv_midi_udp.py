#!/usr/bin/env python3
import sys
import socket
import mido
import time

if len(sys.argv) < 3:
    print("Uso: recv_midi_udp_v3.py <puerto_udp> <puerto_midi_destino>")
    sys.exit(1)

listen_port = int(sys.argv[1])
dst = sys.argv[2]

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
try:
    sock.bind(('0.0.0.0', listen_port))
except OSError as e:
    print(f"ERR_BIND: {e}")
    sys.exit(1)

sock.settimeout(1.0)

try:
    out = mido.open_output(dst)
except Exception as e:
    print(f"ERR_OUT: {e}")
    sys.exit(1)

print(f"LISTENING UDP :{listen_port} -> {dst}", flush=True)
count = 0
try:
    while True:
        try:
            data, addr = sock.recvfrom(4096)
            if not data:
                continue
            try:
                msg = mido.Message.from_bytes(data)
                out.send(msg)
                count += 1
                print(f"[{count}] <- {msg.type} from {addr[0]}", flush=True)
                if count % 20 == 0:
                    # limpiar logs viejos visualmente truncando archivo
                    pass
            except Exception as e:
                print(f"ERR_PARSE len={len(data)}: {e}", flush=True)
        except socket.timeout:
            continue
except KeyboardInterrupt:
    pass
finally:
    out.close()
    sock.close()
