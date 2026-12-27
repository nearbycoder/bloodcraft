#!/usr/bin/env python3
"""How soon a new player can walk on a server with a big plugin, over a home connection.

    python3 tools/assay_join.py [MBIT=20] [MS=40] [PORT=25771]     MS is there and back

An untouched game joins through a line of that speed and delay, holding W from the start. Prints when the
server first sees them move, when every picture is there, and what crossed the line; then the same for a
second visit, with the pictures on their own disk. Exits 1 if walking takes over 3 seconds.
"""
import hashlib, os, shutil, signal, socket, subprocess, sys, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
a = [float(x) for x in sys.argv[1:]] + [20, 40, 25771][len(sys.argv) - 1:]
RATE, DELAY, P = a[0] * 1e6 / 8, a[1] / 2000, int(a[2])
HOME, GAME, TOOL = f"{ROOT}/.build/assayjoin", f"{ROOT}/.build/bloodcraft", f"{ROOT}/.build/bcraft"
running, down, up = [], [], []


def env(who): return {**os.environ, "BLOODCRAFT_HOME": f"{HOME}/{who}", "BLOODCRAFT_SOCKET": f"/tmp/bcaj-{os.getpid()}-{who}"}
def ask(who, line):
    try: r = subprocess.run([TOOL, "-"], input=line + "\n", env=env(who), capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired: return ""
    return (r.stdout + r.stderr).strip()


def pump(a, b, seen):
    """One direction: bytes leave no faster than the line carries them, and arrive half the delay later."""
    line, free = [], 0.0
    ready = threading.Condition()
    def out():
        while True:
            with ready:
                while not line: ready.wait()
                at, d = line.pop(0)
            if (w := at - time.time()) > 0: time.sleep(w)
            if d is None: return b.close()
            seen.append((time.time(), len(d)))
            try: b.sendall(d)
            except OSError: return
    threading.Thread(target=out, daemon=True).start()
    while True:
        try: d = a.recv(8192)
        except OSError: d = b""
        free = max(free, time.time()) + len(d) / RATE
        # What the line hasn't carried yet waits at the sender, as it would in a real one's window.
        if (w := free - time.time() - .25) > 0: time.sleep(w)
        with ready:
            line.append((free + DELAY, d or None))
            ready.notify()
        if not d: return


def door():
    s = socket.create_server(("127.0.0.1", P + 1))
    while True:
        c, _ = s.accept()
        t = socket.create_connection(("127.0.0.1", P))
        for q in (c, t): q.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1); q.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
        threading.Thread(target=pump, args=(t, c, down), daemon=True).start()
        threading.Thread(target=pump, args=(c, t, up), daemon=True).start()


def visit(name):
    down.clear(), up.clear()
    files = [f"assay/{f[:-4]}#{hashlib.sha256(open(f'{ROOT}/plugins/assay/textures/{f}', 'rb').read()).hexdigest()[:8]}+" for f in sorted(os.listdir(f"{ROOT}/plugins/assay/textures"))]
    open(f"{HOME}/ann.play", "w").write("hold w\n" + "\n".join(f"until 60 files = {f}" for f in files) + f"\nshot {name}\nwait 4\n")
    p = subprocess.Popen([GAME, "--script", f"{HOME}/ann.play", "--join", f"127.0.0.1:{P + 1}", "--name", "ann", "--radius", "8", "--size", "1280,720"], cwd=ROOT, env=env("ann"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    running.append(p)
    pictures, bad = [None], [0]
    def read():
        for l in p.stdout:
            if "FAIL" in l: bad[0] += 1; print("  ", l.strip())
            if "/shots/" in l: pictures[0] = time.time()
    threading.Thread(target=read, daemon=True).start()
    while not up: time.sleep(.005)
    t0, first, moved = up[0][0], None, None
    while time.time() - t0 < 60 and not moved:
        d = dict(w.split("=", 1) for w in ask("s", "as ann pos").split() if "=" in w)
        if "x" in d:
            at = tuple(float(d[k]) for k in "xz")
            if first is None: first = at
            elif max(abs(q - w) for q, w in zip(at, first)) > .4: moved = time.time() - t0
        time.sleep(.03)
    p.wait(90)
    cost = lambda t: sum(n for at, n in down if at - t0 <= t) / 1000
    pics = pictures[0] - t0 if pictures[0] else 99
    walks = moved or 99
    print(f"{name}: walking after {walks:.1f} s ({cost(walks):.0f} KB so far), all {len(files)} pictures after {pics:.1f} s ({cost(pics):.0f} KB), {cost(1e9) / 1000:.1f} MB in {p and down[-1][0] - t0:.0f} s", flush=True)
    return walks < 3 and not bad[0]


try:
    shutil.rmtree(HOME, ignore_errors=True)
    os.makedirs(f"{HOME}/s/plugins"), os.makedirs(f"{HOME}/ann")
    for n in sorted(os.listdir(f"{ROOT}/plugins")): os.symlink(f"{ROOT}/plugins/{n}", f"{HOME}/s/plugins/{n}")
    for d in ("sdk", "docs"): os.symlink(f"{ROOT}/{d}", f"{HOME}/s/{d}")
    s = subprocess.Popen([GAME, "--server", "--fresh", "--seed", "41", "--world", "j", "--bind", "127.0.0.1", "--port", str(P)], cwd=ROOT, env=env("s"), stdout=open(f"{HOME}/s/log", "w"), stderr=subprocess.STDOUT)
    running.append(s)
    end = time.time() + 200
    while time.time() < end and "assay v1: running" not in ask("s", "plugins"): time.sleep(.3)
    time.sleep(6)
    ask("s", "time 0.3")
    threading.Thread(target=door, daemon=True).start()
    good = visit("first")
    time.sleep(2)
    good = visit("second") and good
finally:
    for p in running[::-1]:
        if p.poll() is None: p.send_signal(signal.SIGINT)
    for p in running:
        try: p.wait(10)
        except subprocess.TimeoutExpired: p.kill()
sys.exit(not good)
