#!/usr/bin/env python3
"""A server that is held up for longer than anyone waits for silence, on a disk that takes seconds, with a guest who must
notice nothing and an admin whose line is cut in the middle of a push. Takes about a minute. Prints how long the main
loops were held up, by what, and the longest silence each player sat through."""
import os, random, re, shutil, signal, socket, subprocess, sys, tempfile, threading, time

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(R + "/.build", exist_ok=True)
T = tempfile.mkdtemp(prefix="steady.", dir=R + "/.build")
GAME, CLI = os.environ.get("BLOODCRAFT_GAME", R + "/.build/bloodcraft"), R + "/.build/bcraft"
PORT = random.randint(20000, 32000)    # above that, any other program may be given it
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
    try: return subprocess.run([CLI, *args], env=dict(os.environ, BLOODCRAFT_HOME=home, BLOODCRAFT_SOCKET=home + "/s"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=130).stdout.strip()
    except subprocess.TimeoutExpired: return "no answer in 130 s"

def people(name):
    """Who is there, as `name` sees it; nobody while it doesn't answer, whatever its excuse has to say."""
    who = on(name, "who")
    return who.split()[1:] if who.startswith("ok") else []

def until(f, seconds=90):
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

def stall(seconds):
    """Holds the server's loop up, and returns once it is."""
    with open(T + "/stall.new", "w") as f: f.write(str(seconds))
    os.rename(T + "/stall.new", T + "/stall")
    if not until(lambda: not os.path.exists(T + "/stall")): check(False, "the server can be held up", log("srv")[-1500:])

def push(version, meanwhile=None):
    os.makedirs(T + "/ember", exist_ok=True)
    with open(T + "/ember/main.blood", "w") as f: f.write('namespace ember\npub fn on_event(e: sdk.Event) needs { sdk.Game } { if e.is("load") { sdk.run("defitem ember_blade kind=blade color=ff7030 power=%d") } }\n' % version)
    said, t = [], time.time()
    j = threading.Thread(target=lambda: said.append(on("ada", "push", T + "/ember")))
    j.start()
    if meanwhile: time.sleep(0.6); meanwhile()
    j.join()
    return said[0], time.time() - t

def main():
    subprocess.run(["cc", "-shared", "-fPIC", "-O1", "-o", T + "/slow.so", R + "/tools/slow_disk.c"], check=True)
    start("srv", "--server", "--bind", "127.0.0.1", "--port", str(PORT), "--world", "steady", "--fresh", BLOODCRAFT_STALL=T + "/stall")
    if not until(lambda: on("srv", "who").startswith("ok")): return check(False, "the server starts", log("srv"))
    wire = Wire()
    start("ada", "--join", f"127.0.0.1:{wire.port}", "--name", "ada", "--hidden", "400", "--size", "320,200", "--script", "-")
    start("bo", "--join", f"127.0.0.1:{PORT}", "--name", "bo", "--hidden", "400", "--size", "320,200", "--script", "-")
    if not until(lambda: all({"ada", "bo"} <= set(people(n)) for n in ("srv", "ada", "bo"))): return check(False, "two players get in", log("ada") + log("bo"))
    on("srv", "role", "ada", "admin")
    # Tools that connect and then say nothing. The server used to wait 0.2 s for each of them.
    stuck = [socket.socket(socket.AF_UNIX) for _ in range(15)]
    for s in stuck: s.connect(f"{T}/srv/s")
    t = time.time(); who = on("srv", "who"); t = time.time() - t
    check(who.startswith("ok"), f"a tool is answered past fifteen silent ones ({t:.1f} s)", who)
    for s in stuck: s.close()
    said, t = push(1)
    check("version 1" in said, f"a push on a slow disk ({t:.1f} s)", said)
    said, t = push(2, wire.cut)
    check("version 2" in said, f"a push whose line is cut is answered all the same ({t:.1f} s)", said)
    # Longer than a player waits to hear something (8 s), and to be let in (10 s). When it is over, the server finds the
    # question, the end of the line and somebody knocking all at once.
    stall(14)
    said, t = push(3, wire.cut)
    check("version 3" in said, f"and one whose line is cut while the server is held up ({t:.1f} s)", said)
    said, t = push(4)
    check("version 4" in said, f"each was carried out once ({t:.1f} s)", said)
    past = on("srv", "plugin", "log", "ember")
    check("console" not in past and past.count("ada#") == 4, "and all in ada's name", past)
    check(until(lambda: sorted(people("srv")) == ["ada", "bo"]), "both are still there, under their own names", on("srv", "who"))
    for n in ("ada", "bo", "srv"): games[n].send_signal(signal.SIGINT)
    for n in games: games[n].wait(90)
    # What went wrong is judged by what happened. How long things took is only told: it depends on who else is at work here.
    for n in games:
        # A server that has said it is stopping has no loop any more, and waits for its last save.
        flushed = sorted(set(re.findall(r"main loop flushed (.*)", log(n).split("  Stopping.\n")[0])))
        check(not flushed, f"the main loop of {n} never waited for the disk", flushed)
    turns = [(int(ms), what) for ms, what in re.findall(r"slow server turn: (\d+) ms .*?\): (.*)", log("srv"))]
    check(any("held up" in w for _, w in turns), "the server was held up for longer than anyone waits", turns)
    most = max(((ms, w) for ms, w in turns if "held up" not in w), default=(0, "nothing"))
    print(f"     besides that, its longest turn was {most[0]} ms ({most[1]})", flush=True)
    for n in ("bo", "ada"):
        m = re.search(r"longest silence ([\d.]+) s, the longest without news ([\d.]+) s, came back (\d+)", log(n))
        slow = max(((int(ms), at, what) for ms, at, what in re.findall(r"slow frame: (\d+) ms at ([\d.]+ s .*?\)): (.*)", log(n))), default=(0, "", "nothing"))
        back = int(m[3]) if m else -1
        check(back == 0 if n == "bo" else back >= 2, f"{n} came back {back} times" + (f"; longest silence {m[1]} s, without news {m[2]} s, longest frame {slow[0]} ms at {slow[1]}: {slow[2]}" if m else ""), log(n)[-1500:])

try: main()
finally:
    for g in games.values():
        if g.poll() is None: g.kill(); g.wait()
    print(f"{time.time() - born:.0f} s")
    if bad: print(f"logs are in {T}")
    else: shutil.rmtree(T)
sys.exit(bad > 0)
