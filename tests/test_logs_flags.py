"""Regresion: filtros por funcion con flags --funcion en logs show/follow/grep."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RANA = str(REPO / "python/.venv/bin/rana")

# Logs de prueba aparte: no tocar los /tmp reales del puente.
os.environ.setdefault("AR3LYXL_LOG_A", "/tmp/rana_test_a.log")
os.environ.setdefault("AR3LYXL_LOG_B", "/tmp/rana_test_b.log")
os.environ.setdefault("AR3LYXL_LOG_UDP", "/tmp/rana_test_udp.log")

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


def run(*args: str, timeout: float = 20) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            [RANA, *args], capture_output=True, text=True, timeout=timeout, cwd=REPO
        )
    except subprocess.TimeoutExpired as exc:
        # `logs follow` no termina: timeout = exit 124 (como `timeout` de coreutils)
        def _txt(v):
            if isinstance(v, bytes):
                return v.decode("utf-8", "replace")
            return v or ""

        return subprocess.CompletedProcess(
            args, 124, _txt(exc.stdout), _txt(exc.stderr)
        )


# --- unidades: matches / patron ------------------------------------------
from rana.logs.model import matches  # noqa: E402
from rana.logs.service import LogService  # noqa: E402
from rana.logs.adapters.tmpfs_log_store import TmpfsLogStore  # noqa: E402
from rana.shared.config import get_settings  # noqa: E402

L_NOTE = '2026-12-27T16:20:01Z  INFO m: key=69 funcion="note" Nota'
L_BPM = '2026-12-27T16:20:02Z  INFO m: bpm=128.0 funcion="bpm" Setting BPM'
L_CC = '2026-12-27T16:20:03Z  INFO m: controller=7 funcion="cc" CC'

print("== matches ==")
check("None pasa todo", matches(L_NOTE, None))
check("str simple", matches(L_NOTE, "note"))
check("str sin hit", not matches(L_NOTE, "bpm"))
check("lista OR hit", matches(L_NOTE, ["funcion=bpm", "funcion=note"]))
check("lista OR miss", not matches(L_NOTE, ["funcion=bpm", "funcion=cc"]))
check("lista vacia pasa", matches(L_NOTE, []))
check("sin comillas", matches(L_NOTE, "funcion=note"))

# --- servicios con logs de prueba ----------------------------------------
s = get_settings()
Path(s.log_a).write_text("\n".join([L_NOTE, L_BPM, L_CC, L_NOTE]) + "\n")
Path(s.log_b).write_text(L_BPM + "\n")
Path(s.log_udp).unlink(missing_ok=True)

svc = LogService(TmpfsLogStore(s))

print("== service ==")
check("tail str", len(svc.tail("a", pattern="note")) == 2)
check("tail lista OR", len(svc.tail("a", pattern=["funcion=note", "funcion=cc"])) == 3)
check("grep lista", len(svc.grep(["funcion=bpm"])) == 2)
check("grep lista+names", len(svc.grep(["funcion=bpm"], ["a"])) == 1)
try:
    svc.grep([])
    check("grep vacio lanza LogError", False)
except Exception as exc:
    check("grep vacio lanza LogError", type(exc).__name__ == "LogError", str(exc))
check("existing", sorted(svc.existing()) == ["a", "b"])

# --- CLI ------------------------------------------------------------------
print("== cli show ==")
r = run("logs", "show", "a", "--note")
check("show --note", r.returncode == 0 and r.stdout.count("funcion=") == 2, r.stdout + r.stderr)
r = run("logs", "show", "a", "--note", "--cc")
check("show --note --cc (OR)", r.returncode == 0 and r.stdout.count("funcion=") == 3, r.stdout)
r = run("logs", "show", "a", "--bpm")
check("show --bpm", r.returncode == 0 and "Setting BPM" in r.stdout, r.stdout)
r = run("logs", "show", "a", "--note", "funcion=cc")
check("show flags+texto (AND vacio)", r.returncode == 0 and "sin coincidencias" in r.stdout, r.stdout)
r = run("logs", "show", "a", "note")
check("show texto libre sigue funcionando", r.returncode == 0 and r.stdout.count("funcion=") == 2, r.stdout)
r = run("logs", "show", "udp", "--note")
check("show log inexistente avisa", r.returncode == 1 and "no existe en esta PC" in r.stdout, r.stdout)

print("== cli grep ==")
r = run("logs", "grep", "--note")
check("grep --note", r.returncode == 0 and r.stdout.count("a |") == 2, r.stdout)
r = run("logs", "grep", "--note", "b")
check("grep --note b (desvio a log)", r.returncode == 0 and "sin coincidencias" in r.stdout, r.stdout)
r = run("logs", "grep", "--bpm", "b")
check("grep --bpm b", r.returncode == 0 and "b |" in r.stdout, r.stdout)
r = run("logs", "grep")
check("grep sin args -> uso", r.returncode == 2 and "uso:" in r.stdout, r.stdout)
r = run("logs", "grep", "funcion=deck")
check("grep texto sigue funcionando", r.returncode == 0 and "sin coincidencias" in r.stdout, r.stdout)

print("== cli follow ==")
r = run("logs", "follow", "--note", "-H", "3", timeout=3)
check(
    "follow --note con historial",
    r.returncode in (124, 0, -15) and r.stdout.count("INFO m:") == 2,
    r.stdout + r.stderr,
)
r = run("logs", "follow", "udp", "--note", timeout=10)
check(
    "follow log inexistente sale con error",
    r.returncode == 1 and "no existe en esta PC" in r.stdout,
    r.stdout + r.stderr,
)
r = run("logs", "follow", "--help")
check("follow --help lista flags", "--note" in r.stdout and "--vu" in r.stdout, r.stdout)
r = run("logs", "show", "--help")
check("show --help lista flags", "--program" in r.stdout and "--raw" in r.stdout, r.stdout)
r = run("logs", "grep", "--help")
check("grep --help lista flags", "--sysex" in r.stdout and "--pitch" in r.stdout, r.stdout)

# follow en vivo: solo entran las lineas del flag
Path(s.log_a).write_text("")
out = Path("/tmp/opencode/follow_live.txt")
p = subprocess.Popen(
    [RANA, "logs", "follow", "a", "--note", "-H", "0"],
    cwd=REPO,
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)
time.sleep(1.5)
with open(s.log_a, "a") as fh:
    fh.write(L_NOTE + "\n")
    fh.write(L_BPM + "\n")
    fh.write(L_NOTE + "\n")
time.sleep(2.0)
p.terminate()
try:
    stdout, _ = p.communicate(timeout=5)
except subprocess.TimeoutExpired:
    p.kill()
    stdout, _ = p.communicate()
out.write_text(stdout or "")
check(
    "follow en vivo filtra por flag",
    stdout.count("INFO m:") == 2 and "Setting BPM" not in stdout,
    repr(stdout),
)

print(f"\n{ok} ok, {len(fails)} fallos")
if fails:
    for f in fails:
        print(" -", f)
    sys.exit(1)
