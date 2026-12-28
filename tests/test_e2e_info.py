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
RANA = REPO / "python/.venv/bin/rana"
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
env.pop("RANAFM_UDP_TARGETS", None)  # no queremos el .env de la red real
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

    # --- CLI: pitch acepta valores negativos sin usar `--` ----------------
    print("== CLI: pitch negativo ==")
    env_cli = dict(
        os.environ,
        RANAFM_TEMPO_HOST="127.0.0.1",
        RANAFM_TEMPO_PORT=str(CTL_PORT),
    )
    datagrams.clear()
    p = subprocess.run(
        [str(RANA), "source", "pitch", "-819", "-c", "2"],
        capture_output=True,
        text=True,
        timeout=25,
        cwd=REPO,
        env=env_cli,
    )
    check(
        "`rana source pitch -819` no choca con el parser",
        p.returncode == 0,
        f"rc={p.returncode} out={p.stdout!r} err={p.stderr!r}",
    )
    check("imprime PITCH -819 canal 2", "PITCH -819 canal 2" in p.stdout, p.stdout)
    wait_udp(1)
    u = -819 + 8192
    esperado = bytes([0xE0 | 2, u & 0x7F, (u >> 7) & 0x7F])
    check(
        "pitch -819 -> 14 bits (0xE2 LSB MSB)",
        esperado in datagrams,
        f"esperado={esperado.hex()} udp={[d.hex() for d in datagrams[:3]]}",
    )

    # positivos y limite inferior siguen valiendo
    p = subprocess.run(
        [str(RANA), "source", "pitch", "8191"],
        capture_output=True,
        text=True,
        timeout=25,
        cwd=REPO,
        env=env_cli,
    )
    check(
        "`rana source pitch 8191` (positivo)",
        p.returncode == 0 and "PITCH 8191" in p.stdout,
        f"rc={p.returncode} out={p.stdout!r}",
    )
    p = subprocess.run(
        [str(RANA), "source", "pitch", "-8193"],
        capture_output=True,
        text=True,
        timeout=25,
        cwd=REPO,
        env=env_cli,
    )
    check(
        "fuera de rango avisa (no usage-error)",
        p.returncode == 1 and "pitch" in (p.stdout + p.stderr),
        f"rc={p.returncode} out={p.stdout!r} err={p.stderr!r}",
    )
    p = subprocess.run(
        [str(RANA), "source", "pitch"],
        capture_output=True,
        text=True,
        timeout=25,
        cwd=REPO,
        env=env_cli,
    )
    check(
        "sin valor -> Missing argument (exit 2)",
        p.returncode == 2 and "Missing argument" in (p.stdout + p.stderr),
        f"rc={p.returncode} out={p.stdout!r}",
    )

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

    # --- follower (modo --follow): las notas tienen que loguearse ---------
    # Regresion: antes el `if self.follow { … return }` descartaba todo
    # NoteOn y el log `b` no mostraba ni notas ni VU.
    print("== follower (--follow) loguea notas ==")
    LOG_F = Path("/tmp/rana_e2e_follow.log")
    LOG_F.write_text("")
    env_f = dict(os.environ, RUST_LOG="midilink=info")
    env_f.pop("RANAFM_UDP_TARGETS", None)
    proc_f = subprocess.Popen(
        [str(BIN), "--name", "TestFollower", "--follow", "--ctl-port", "0"],
        cwd=REPO,
        stdout=open(LOG_F, "ab", buffering=0),
        stderr=subprocess.STDOUT,
        env=env_f,
        start_new_session=True,
    )
    try:
        time.sleep(1.5)
        try:
            import mido
        except ImportError:
            print("  --  mido no disponible: se omite el test de follower")
            mido = None
        if mido:
            names = mido.get_output_names()
            p_in = next((n for n in names if "MIDILink input:TestFollower" in n), None)
            check("puerto de entrada del follower visible", p_in is not None, str(names))
            if p_in:
                with mido.open_output(p_in) as o:
                    o.send(mido.Message("note_on", note=40, velocity=100))  # nota
                    time.sleep(0.2)
                    o.send(mido.Message("note_on", note=70, velocity=90))  # rango VU
                    time.sleep(0.2)
                    # tecla 0x34 = BPM del mapping: en follow NO se recalcula
                    o.send(mido.Message("note_on", note=0x34, velocity=77))
                    time.sleep(1.3)  # deja pasar el tope de 1 linea/seg
                ftxt = LOG_F.read_text(errors="replace")
                check(
                    "follower loguea nota (funcion=note)",
                    'funcion="note"' in ftxt,
                    ftxt[-400:],
                )
                check(
                    "follower loguea VU (funcion=vu)",
                    'funcion="vu"' in ftxt,
                    ftxt[-400:],
                )
                # log_bpm (recalculo) lleva `src=`; el watcher de Link no.
                check(
                    "follower no recalcula tempo (sin src=)",
                    "src=" not in ftxt,
                    ftxt[-400:],
                )
    finally:
        proc_f.terminate()
        try:
            proc_f.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc_f.kill()

    # --- entrada MIDI (fuente mixxx): INFO con tope de 1 linea/segundo ----
    r = cmd("SOURCE mixxx")
    check("SOURCE mixxx -> OK", r.startswith("OK "), r)
    try:
        import mido

        names = mido.get_output_names()
        # El nombre lleva el `--name` del Link: así no se pilla el midilink
        # de producción (que también se llama "MIDILink input").
        target = next((n for n in names if "MIDILink input:TestLink" in n), None)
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
