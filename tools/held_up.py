#!/usr/bin/env python3
"""A friend joins as the first thing they do, while one of the two games stands still, as a machine without a graphics chip
does over the first picture of a world. They have to get in all the same. Three pairs of games side by side, about 25 s."""
import os, random, shutil, subprocess, sys, tempfile, threading, time

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME, CLI = os.environ.get("BLOODCRAFT_GAME", R + "/.build/bloodcraft"), R + "/.build/bcraft"
os.makedirs(R + "/.build", exist_ok=True)
T = tempfile.mkdtemp(prefix="held.", dir=R + "/.build")
bad, games = 0, []
# Longer than the ten seconds a guest waits for a word, and than the six a server waits for a stranger's.
CASES = {
    "the host stands still right after greeting them": ("host", {"HELD_AFTER": "send", "HELD_MS": "13000"}),
    "the host stands still before it can greet them": ("host", {"BLOODCRAFT_STALL": "stall"}),
    "their own game stands still once it has knocked": ("guest", {"HELD_AFTER": "recv", "HELD_MS": "8000"}),
}

def start(home, name, env, *args):
    os.makedirs(home)
    for d in ("sdk", "docs", "shaders", "assets"): os.symlink(f"{R}/{d}", f"{home}/{d}")
    e = dict(os.environ, BLOODCRAFT_HOME=home, BLOODCRAFT_SOCKET=home + "/s", **env)
    if "HELD_MS" in env: e["LD_PRELOAD"] = T + "/held_up.so"
    if "BLOODCRAFT_STALL" in env: e.update(BLOODCRAFT_STALL=home + "/stall", BLOODCRAFT_SLOW="1000")
    games.append(subprocess.Popen([GAME, "--hidden", "120", "--size", "320,200", "--name", name, *args], cwd=home, env=e, stdout=open(home + "/log", "w"), stderr=subprocess.STDOUT))
    return games[-1]

def ask(home, *args):
    try: return subprocess.run([CLI, *args], env=dict(os.environ, BLOODCRAFT_HOME=home, BLOODCRAFT_SOCKET=home + "/s"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60).stdout
    except subprocess.TimeoutExpired: return ""

def until(f, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if f(): return True
        time.sleep(0.2)
    return False

def one(k, what, who, env, port):
    global bad
    host, guest = f"{T}/{k}h", f"{T}/{k}g"
    start(host, "host", env if who == "host" else {}, "--world", "attic", "--creative", "--port", str(port))
    ready = until(lambda: ask(host, "who").startswith("ok"), 60)
    if "BLOODCRAFT_STALL" in env:
        with open(host + "/stall.new", "w") as f: f.write("13")
        os.rename(host + "/stall.new", host + "/stall")
        until(lambda: not os.path.exists(host + "/stall"), 30)
    t = time.time()
    g = start(guest, "gast", env if who == "guest" else {}, "--join", f"127.0.0.1:{port}")
    came = ready and until(lambda: g.poll() is not None or "gast" in ask(host, "players"), 60) and g.poll() is None
    t = time.time() - t
    log = open(guest + "/log", errors="replace").read()
    held = "HELD_MS" not in env or "held up after" in open((host if who == "host" else guest) + "/log", errors="replace").read()
    fine = came and held and t > 6
    print(("ok   " if fine else "FAIL ") + f"{what}: they get in after {t:.0f} s" + ("" if fine else f"\n     in: {came}, held up: {held}\n{log[-800:]}"), flush=True)
    bad += not fine

try:
    subprocess.run(["cc", "-shared", "-fPIC", "-O1", "-o", T + "/held_up.so", R + "/tools/held_up.c"], check=True)
    port = random.randint(20000, 32000)    # above that, any other program may be given it
    todo = [threading.Thread(target=one, args=(k, what, *c, port + k)) for k, (what, c) in enumerate(CASES.items())]
    for j in todo: j.start()
    for j in todo: j.join()
finally:
    for g in games:
        if g.poll() is None: g.kill(); g.wait()
    if bad: print(f"logs are in {T}")
    else: shutil.rmtree(T)
sys.exit(bad > 0)
