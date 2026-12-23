#!/usr/bin/env python3
"""A server that is held up for longer than anyone waits for silence, on a disk that takes seconds, with a guest who must
notice nothing and an admin whose line is cut in the middle of a push. Takes just under a minute. Prints how long the main
loops were held up, by what, and the longest silence each player sat through."""
import os, random, re, shutil, signal, socket, subprocess, sys, tempfile, threading, time

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(R + "/.build", exist_ok=True)
T = tempfile.mkdtemp(prefix="steady.", dir=R + "/.build")
GAME, CLI = os.environ.get("BLOODCRAFT_GAME", R + "/.build/bloodcraft"), R + "/.build/bcraft"
PORT = random.randint(20000, 40000)
bad, games = 0, {}
born = time.time()

def check(ok, what, more=""):
    global bad
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f"\n     got: {more}"), flush=True)
    bad += not ok

def start(name, *args, **env):
    home = f"{T}/{name}"
    os.makedirs(home + "/plugins")
    for d in ("sdk", "docs"): os.symlink(f"{R}/{d}", f"{home}/{d}")
    e = dict(os.environ, BLOODCRAFT_HOME=home, BLOODCRAFT_SOCKET=home + "/s", BLOODCRAFT_SLOW="250", LD_PRELOAD=T + "/slow.so", SLOW_DISK="1500", SLOW_DISK_FROM="9000", **env)
    games[name] = subprocess.Popen([GAME, *args], cwd=home, env=e, stdout=open(home + "/log", "w"), stderr=subprocess.STDOUT)

def on(name, *args):
    home = f"{T}/{name}"
    try: return subprocess.run([CLI, *args], env=dict(os.environ, BLOODCRAFT_HOME=home, BLOODCRAFT_SOCKET=home + "/s"), capture_output=True, text=True, timeout=50).stdout.strip()
    except subprocess.TimeoutExpired: return "no answer in 50 s"

def until(f, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        if f(): return True
        time.sleep(0.1)
    return False

class Wire:
    """Stands between a game and the server, and can be cut."""
    def __init__(self):
        self.ends = []
        self.ear = socket.create_server(("127.0.0.1", 0))
        self.port = self.ear.getsockname()[1]
        threading.Thread(target=self.listen, daemon=True).start()
    def listen(self):
        while True:
            a, _ = self.ear.accept()
            try: b = socket.create_connection(("127.0.0.1", PORT))
            except OSError: a.close(); continue
            self.ends += [a, b]
            for x, y in ((a, b), (b, a)): threading.Thread(target=self.carry, args=(x, y), daemon=True).start()
    def carry(self, x, y):
        try:
            while (d := x.recv(65536)): y.sendall(d)
        except OSError: pass
        for s in (x, y):
            try: s.shutdown(socket.SHUT_RDWR)
            except OSError: pass
    def cut(self):
        for s in self.ends:
            try: s.shutdown(socket.SHUT_RDWR)
            except OSError: pass
        self.ends = []

def log(name): return open(f"{T}/{name}/log", errors="replace").read()

def push(version, meanwhile=None):
    os.makedirs(T + "/ember", exist_ok=True)
    open(T + "/ember/main.blood", "w").write('namespace ember\npub fn on_event(e: sdk.Event) needs { sdk.Game } { if e.is("load") { sdk.run("defitem ember_blade kind=blade color=ff7030 power=%d") } }\n' % version)
    said, t = [], time.time()
    j = threading.Thread(target=lambda: said.append(on("ada", "push", T + "/ember")))
    j.start()
    if meanwhile: time.sleep(0.6); meanwhile()
    j.join()
    return said[0], time.time() - t

def main():
    subprocess.run(["cc", "-shared", "-fPIC", "-O1", "-o", T + "/slow.so", R + "/tools/slow_disk.c"], check=True)
    # Held up at 20 s for 10 s: longer than a player waits to hear something (8 s).
    start("srv", "--server", "--bind", "127.0.0.1", "--port", str(PORT), "--world", "steady", "--fresh", BLOODCRAFT_STALL="20 10")
    if not until(lambda: on("srv", "who").startswith("ok")): return check(False, "the server starts", log("srv"))
    wire = Wire()
    start("ada", "--join", f"127.0.0.1:{wire.port}", "--name", "ada", "--hidden", "200", "--size", "320,200", "--script", "-")
    start("bo", "--join", f"127.0.0.1:{PORT}", "--name", "bo", "--hidden", "200", "--size", "320,200", "--script", "-")
    if not until(lambda: all(n in on("srv", "who") for n in ("ada", "bo")) and "bo" in on("ada", "who")): return check(False, "two players get in", log("ada") + log("bo"))
    since = time.time()
    on("srv", "role", "ada", "admin")
    # Tools that connect and then say nothing. The server used to wait 0.2 s for each of them.
    stuck = [socket.socket(socket.AF_UNIX) for _ in range(15)]
    for s in stuck: s.connect(f"{T}/srv/s")
    t = time.time(); who = on("srv", "who"); t = time.time() - t
    check(who.startswith("ok") and t < 2.5, f"fifteen silent tools don't hold up the next one ({t:.1f} s)", who)
    for s in stuck: s.close()
    said, t = push(1)
    check("version 1" in said, f"a push on a slow disk ({t:.1f} s)", said)
    said, t = push(2, wire.cut)
    check("version 2" in said, f"a push whose line is cut is answered all the same ({t:.1f} s)", said)
    said, t = push(3)
    check("version 3" in said, f"and was carried out once ({t:.1f} s)", said)
    until(lambda: "held up" in log("srv") and time.time() - since > 38, 45)
    who = on("srv", "who")
    check("ada" in who and "bo" in who, "both are still there", who)
    for n in ("ada", "bo", "srv"): games[n].send_signal(signal.SIGINT)
    for n in games: games[n].wait(60)
    turns = [(int(ms), what) for ms, what in re.findall(r"slow server turn: (\d+) ms .*?\): (.*)", log("srv"))]
    check(any(ms > 9000 and "held up" in w for ms, w in turns), "the server was held up for longer than anyone waits", turns)
    most = max(((ms, w) for ms, w in turns if "held up" not in w), default=(0, "nothing"))
    check(most[0] < 5000, f"besides that, its longest turn was {most[0]} ms ({most[1]})", turns)
    for n, times in (("bo", 0), ("ada", 1)):
        m = re.search(r"longest silence ([\d.]+) s, the longest without news ([\d.]+) s, came back (\d+)", log(n))
        slow = max((int(x) for x in re.findall(r"slow frame: (\d+) ms", log(n))), default=0)
        # A game that waits for a graphics chip many share hears nothing meanwhile. That is no fault of the line.
        check(m and float(m[1]) < max(6, slow / 1000 + 2) and int(m[3]) == times, f"{n} came back {times} times" + (f"; longest silence {m[1]} s, without news {m[2]} s, longest frame {slow} ms" if m else ""), log(n)[-1500:])

try: main()
finally:
    for g in games.values():
        if g.poll() is None: g.kill(); g.wait()
    print(f"{time.time() - born:.0f} s")
    if bad: print(f"logs are in {T}")
    else: shutil.rmtree(T)
sys.exit(bad > 0)
