"""E2E: niveles de log de midilink (INFO con tope, comandos CTL sin tope).

Arranca el binario real con puerto de control y un listener UDP local,
y comprueba:
  - respuestas OK de los comandos del puerto de control,
  - bytes MIDI exactos hacia el follower (UDP),
  - que los comandos manuales se loguean SIEMPRE a nivel INFO (force),
  - que la entrada MIDI (fuente Mixxx) se loguea a INFO con tope 1/s.
"""

from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BIN = REPO / "pc1/midilink/target/release/midilink"
LOG = Path("/tmp/rana_e2e_info.log")
CTL_PORT = 19101
UDP_PORT = 19111

ok = 0
fails: list[str] = []


def check(name: str, cond: bool, extra: str = "") -> None:
    global ok
    if cond:
        ok += 1
        print(f"  ok  {name}")
    else:
        fails.append(name)
        print(f"FAIL  {name} {extra}")


if not BIN.exists():
    print("binario no compilado:", BIN)
    sys.exit(2)

LOG.parent.mkdir(parents=True, exist_ok=True)
LOG.write_text("")

# --- listener UDP (hace de follower) --------------------------------------
recv_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
recv_sock.bind(("127.0.0.1", UDP_PORT))
recv_sock.settimeout(0.3)
datagrams: list[bytes] = []


def pump() -> None:
    while True:
        try:
            datagrams.append(recv_sock.recv(4096))
        except socket.timeout:
            continue
        except OSError:
            return


import threading  # noqa: E402

threading.Thread(target=pump, daemon=True).start()

# --- arranque de midilink --------------------------------------------------
env = dict(os.environ, RUST_LOG="midilink=info")
env.pop("AR3LYXL_UDP_TARGETS", None)  # no queremos el .env de la red real
proc = subprocess.Popen(
    [
        str(BIN),
        "--name",
        "TestLink",
        "--udp-target",
        f"127.0.0.1:{UDP_PORT}",
        "--ctl-port",
        str(CTL_PORT),
        "--source",
        "manual",
    ],
    cwd=REPO,
    stdout=open(LOG, "ab", buffering=0),
    stderr=subprocess.STDOUT,
    env=env,
    start_new_session=True,
)

ctl = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
ctl.settimeout(2.0)


def cmd(text: str) -> str:
    ctl.sendto(text.encode(), ("127.0.0.1", CTL_PORT))
    try:
        data, _ = ctl.recvfrom(4096)
        return data.decode("utf-8", "replace")
    except socket.timeout:
        return "<sin respuesta>"


def wait_udp(min_count: int, seconds: float = 3.0) -> None:
    end = time.time() + seconds
    while time.time() < end and len(datagrams) < min_count:
        time.sleep(0.05)


def log_text() -> str:
    return LOG.read_text(errors="replace")


try:
    time.sleep(2.0)

    print("== comandos CTL ==")
    r = cmd("PING")
    check("PING -> OK PONG", r.strip() == "OK PONG", r)
    r = cmd("SOURCE?")
    check("SOURCE? -> OK manual", r.startswith("OK "), r)

    datagrams.clear()
    r = cmd("NOTE 69 100")
    check("NOTE responde OK", r.strip() == "OK NOTE", r)
    wait_udp(1)
    check(
        "NOTE llega por UDP",
        datagrams and datagrams[0] == bytes([0x90, 69, 100]),
        repr(datagrams[:3]),
    )

    datagrams.clear()
    r = cmd("PLAY")
    check("PLAY responde OK", r.strip() == "OK PLAY", r)
    wait_udp(1)
    check("PLAY -> 0x90 0x38 127", datagrams[:1] == [bytes([0x90, 0x38, 127])], repr(datagrams[:2]))

    datagrams.clear()
    r = cmd("CC 7 90")
    check("CC responde OK", r.strip() == "OK CC", r)
    wait_udp(1)
    check("CC -> 0xB0 7 90", datagrams[:1] == [bytes([0xB0, 7, 90])], repr(datagrams[:2]))

    datagrams.clear()
    for i in range(6):
        # claves fuera del rango VU (0x40-0x6C = 64-108)
        cmd(f"NOTE {[60, 61, 62, 63, 36, 37][i]} 100")
    time.sleep(0.5)
    txt = log_text()
    ctl_notes = [
        ln
        for ln in txt.splitlines()
        if 'funcion="note"' in ln and "INFO" in ln and "key=" in ln
    ]
    check(
        "6 NOTE seguidos -> 6 lineas INFO (force, sin tope)",
        len(ctl_notes) >= 6,
        f"lines={len(ctl_notes)}",
    )
    check(
        "las 6 notas manuales llegan por UDP",
        len([d for d in datagrams if len(d) == 3 and d[0] == 0x90]) >= 6,
        f"udp={len(datagrams)}",
    )

    # --- entrada MIDI (fuente mixxx): INFO con tope de 1 linea/segundo ----
    r = cmd("SOURCE mixxx")
    check("SOURCE mixxx -> OK", r.startswith("OK "), r)
    try:
        import mido

        names = mido.get_output_names()
        target = next((n for n in names if "MIDILink input" in n), None)
        check("puerto de entrada de midilink visible", target is not None, str(names))
        if target:
            before = len(
                [
                    ln
                    for ln in log_text().splitlines()
                    if 'funcion="note"' in ln and "INFO" in ln
                ]
            )
            with mido.open_output(target) as out:
                datagrams.clear()
                for i in range(30):
                    out.send(mido.Message("note_on", note=40 + (i % 20), velocity=90))
                    time.sleep(0.01)
            wait_udp(30, seconds=4.0)
            time.sleep(1.2)  # deja pasar la ventana de tope (1/s)
            after = [
                ln
                for ln in log_text().splitlines()
                if 'funcion="note"' in ln and "INFO" in ln
            ]
            nuevos = len(after) - before
            check(
                "30 notas de entrada -> UDP recibe las 30",
                len(datagrams) >= 30,
                f"udp={len(datagrams)}",
            )
            check(
                "entrada logueada a INFO con tope (~1/s, no 30)",
                1 <= nuevos <= 5,
                f"nuevas={nuevos}",
            )
    except ImportError:
        print("  --  mido no disponible: se omite el test de tope de entrada")

    # --- el tope no impide seguir viendo (1 linea/seg) ---------------------
    txt = log_text()
    check("log contiene funcion=note", 'funcion="note"' in txt)
    check("log en nivel INFO (sin --debug)", " INFO " in txt)
    check("log sin lineas DEBUG", " DEBUG " not in txt, "")

finally:
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    ctl.close()
    recv_sock.close()

print(f"\n{ok} ok, {len(fails)} fallos")
if fails:
    for f in fails:
        print(" -", f)
    sys.exit(1)
