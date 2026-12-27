#!/usr/bin/env python3
"""Tests bloodcraft-server the way someone who runs one meets it.

    tools/server_test.py                     everything, in about half a minute
    tools/server_test.py --root DIR          run the server inside an unpacked system image instead
    tools/server_test.py --only NAME         one part: settings, play, seeds, pair, crash, disk, idle, busy, fliers, backups, compile, moves, old, crowd, logs, invite

A guest is a real game with no window. Every server started here is stopped again.
"""
import atexit, os, random, re, select, shutil, signal, socket, subprocess, sys, tempfile, threading, time
os.environ['BLOODCRAFT_ONLY_PATH'] = '1'    # never the real agent of whoever runs this: it is signed in and costs money

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER = os.environ.get("BLOODCRAFT_SERVER", f"{ROOT}/.build/bloodcraft-server")
GAME = os.environ.get("BLOODCRAFT_GAME", f"{ROOT}/.build/bloodcraft")
IMAGE = sys.argv[sys.argv.index("--root") + 1] if "--root" in sys.argv else None
TMP = tempfile.mkdtemp(prefix="bcs-")
ENV = {k: v for k, v in os.environ.items() if not k.startswith("BLOODCRAFT_")}
bad, live, lock = [], [], threading.Lock()


def ok(cond, what, more=""):
    with lock:
        print(("ok   " if cond else "FAIL ") + what + ("" if cond else f"   {more}"), flush=True)
        if not cond:
            bad.append(what)
    return cond


def port():
    # Below the ones the system hands out by itself, or a guest's own connection could take it before the server does.
    while True:
        n = random.randrange(12000, 32000)
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", n))
                return n
            except OSError:
                pass


class Server:
    def __init__(self, home, *flags, env=None, wait=True, port_=None):
        self.home, self.port = home, port_ or port()
        os.makedirs(home, exist_ok=True)
        self.flags, self.env = list(flags), env or {}
        self.start(wait)

    def argv(self, *flags):
        a = [SERVER, "--home", self.home, *flags]
        if not IMAGE:
            return a
        return ["bwrap", "--bind", IMAGE, "/", "--proc", "/proc", "--dev", "/dev", "--bind", TMP, TMP, "--ro-bind", os.path.dirname(SERVER), os.path.dirname(SERVER), "--die-with-parent", *a]

    def start(self, wait=True):
        self.log = open(f"{self.home}/out", "ab")
        self.p = subprocess.Popen(self.argv("--port", str(self.port), "--bind", "127.0.0.1", *self.flags), stdin=subprocess.PIPE, stdout=self.log, stderr=self.log, env={**ENV, **self.env})
        live.append(self.p)
        if wait and not self.until(lambda: self.cmd("health").startswith("ok"), 15):
            raise SystemExit(f"FAIL the server never answered:\n{self.out()}")

    def once(self, *flags, env=None):
        r = subprocess.run(self.argv(*flags), capture_output=True, text=True, timeout=60, env={**ENV, **(env or {})}, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout + r.stderr

    def out(self):
        return open(f"{self.home}/out").read()

    def cmd(self, *lines):
        try:
            s = socket.socket(socket.AF_UNIX)
            s.settimeout(40)
            s.connect(f"{self.home}/server.sock")
            s.sendall("\n".join(lines).encode())
            s.shutdown(socket.SHUT_WR)
            r = b""
            while b := s.recv(65536):
                r += b
            return r.decode()
        except OSError:
            return ""

    @staticmethod
    def until(f, secs=10):
        end = time.time() + secs * 4  # A busy machine is slow, and waiting longer only costs time when something is wrong.
        while time.time() < end:
            if f():
                return True
            time.sleep(0.03)
        return False

    def pid(self):
        """The server itself, inside bwrap if it is in there."""
        if not IMAGE:
            return self.p.pid
        for q in os.listdir("/proc"):
            if q.isdigit():
                try:
                    a = open(f"/proc/{q}/cmdline", "rb").read().split(b"\0")
                except OSError:
                    continue
                if a[0] == SERVER.encode() and self.home.encode() in a:
                    return int(q)

    def stop(self, sig=signal.SIGTERM):
        os.kill(self.pid(), sig)
        return self.p.wait(60)

    def world(self, name="home"):
        return f"{self.home}/worlds/{name}.blood-world"


def guest(at, script, name="ada", *more, env=None):
    """A game with no window that joins, does as told and leaves. Returns (exit code, what it said)."""
    home = tempfile.mkdtemp(dir=TMP, prefix="g-")
    open(f"{home}/s", "w").write(script)
    r = subprocess.run([GAME, "--join", at if isinstance(at, str) else f"127.0.0.1:{at}", "--script", f"{home}/s", "--name", name, "--size", "320,200", "--radius", "4", *more],
                       capture_output=True, text=True, timeout=100, env={**ENV, "BLOODCRAFT_HOME": home, "BLOODCRAFT_SOCKET": f"{home}/g", **(env or {})})
    return r.returncode, r.stdout + r.stderr


def at_terminal(home):
    """Starts a server at a terminal of its own, stops it once it is up, and returns what the terminal showed."""
    os.makedirs(home)
    ours, its = os.openpty()
    s = Server.__new__(Server)
    s.home = home
    p = subprocess.Popen(s.argv("--port", str(port()), "--bind", "127.0.0.1"), stdin=its, stdout=its, stderr=its, env=ENV)
    live.append(p)
    os.close(its)
    s.until(lambda: s.cmd("health").startswith("ok"), 15)
    said = ""
    while "/claim " not in said and select.select([ours], [], [], 15)[0]:    # one read may bring only a part
        said += os.read(ours, 65536).decode(errors="replace")
    p.terminate()
    p.wait(60)
    os.close(ours)
    return said


def settings():
    s = Server(f"{TMP}/set", "--max-players", "3", "--motd", "Mind the step.")
    conf = open(f"{s.home}/server.conf").read()
    ok("max_players = 3" in conf and "# " in conf, "the first start writes a commented settings file with what was chosen")
    ok("Join with: 127.0.0.1" in s.out(), "and says how to connect")
    ok("/claim" not in s.out() and "bcraft claim" in s.out(), "a log gets no claim code, only where to ask for one")
    code = re.search(r"/claim (\S+)", s.cmd("claim"))
    ok(bool(code) and guest(s.port, f"wait 0.6\ntap /\nwait 0.2\ntype claim {code[1]}\ntap enter\nwait 0.6")[0] == 0, "a guest types the code it gives")
    ok(code[1] not in s.out(), "which stays out of the log")
    ok("owner" in s.cmd("roles").lower(), "and owns the world", s.cmd("roles"))
    ok(s.once("--check")[0] == 0, "--check passes a right file")
    code, said = s.once("--port", str(port()))
    ok(code == 1 and "already running" in said, "a second server in the same folder is refused", said)
    t = Server(f"{TMP}/set2", port_=s.port, wait=False)
    ok(t.p.wait(60) == 1 and "can't listen on port" in t.out(), "a taken port is a clear line, not a crash", t.out())
    code, said = s.once("--check", "--max-player", "2", "--mode", "hard", "--password", "x")
    ok(code == 2 and "did you mean max_players" in said and "survival or creative" in said and "process list" in said and "\"x\"" not in said, "wrong settings are each named, and secrets refused as flags", said)
    open(f"{s.home}/server.conf", "a").write("\nmode = creative\n")
    ok("set twice" in s.cmd("config reload"), "a broken edit changes nothing while running")
    open(f"{s.home}/server.conf", "w").write(conf.replace("max_players = 3", "max_players = 7").replace("mode = survival", "mode = creative"))
    s.flags = []
    os.kill(s.pid(), signal.SIGHUP)
    lent = [s.cmd("rule serveragent")]
    for now in ("on", "off"):
        open(f"{s.home}/server.conf", "w").write(conf.replace("agent = off", f"agent = {now}"))
        lent.append(s.cmd("config reload") + s.cmd("rule serveragent"))
    ok("off" in lent[0] and " on" in lent[1] and " off" in lent[2], "the server's own agent is off until the settings say so", str(lent))
    open(f"{s.home}/server.conf", "w").write(conf.replace("max_players = 3", "max_players = 7").replace("mode = survival", "mode = creative"))
    s.cmd("config reload")
    code, said = s.once("--check")
    ok(code == 2 and "is a survival world" in said, "a world's mode can't be changed by its settings", said)
    ok("max_players = 3" in s.cmd("config"), "a flag still beats the file after a reload", s.cmd("config"))
    ok("/claim " in at_terminal(f"{TMP}/set4"), "somebody at a terminal is shown a claim code right away")
    ok(s.stop() == 0 and "Saved" in s.out(), "SIGTERM saves and exits with 0")
    s.start(wait=False)
    ok(s.p.wait(60) == 2, "and it won't start as another mode")
    s = Server(f"{TMP}/set3", env={"BLOODCRAFT_PASSWORD": "opensesame", "BLOODCRAFT_WHO": "anyone"})
    ok("opensesame" not in open(f"{s.home}/server.conf").read() + s.out() + s.cmd("config"), "a password from the environment is never written or printed")
    ok(b"opensesame" not in read(f"/proc/{s.pid()}/environ"), "nor left where a program it starts would inherit it")
    ok("error" not in s.cmd("config reload") and "password" in guest(s.port, "wait 0.2")[1].lower(), "and is asked for at the door, also after a reload")
    ok(guest(s.port, "wait 0.2", "ada", "--password", "opensesame")[0] == 0, "and lets in who knows it")
    s.p.stdin.write(b"health\nstop\n")
    s.p.stdin.flush()
    ok(s.p.wait(60) == 0 and "0 of 16 players" in s.out(), "the console answers, and stop stops")


def play():
    s = Server(f"{TMP}/play", "--mode", "creative", "--seed", "5", "--motd", "Mind the step.", "--autosave-minutes", "60")
    w = socket.socket(socket.AF_UNIX)
    w.settimeout(1)
    w.connect(f"{s.home}/server.sock")
    w.sendall(b"watch\n")
    w.shutdown(socket.SHUT_WR)
    r = {}
    t = threading.Thread(target=lambda: r.update(g=guest(s.port, "wait 2\nexpect see Mind the step\nmove 0 900\nwait 1\npress left\nwait 0.6\nrelease left\nwait 0.6")))
    t.start()
    ok(s.until(lambda: "ada" in s.cmd("who"), 20), "a guest joins")
    m = re.search(r"x=(-?\d+)\D+y=(-?\d+)\D+z=(-?\d+)", s.cmd("pos"))
    ok(bool(m), "the console can ask where they are", s.cmd("pos"))
    x, y, z = map(int, m.groups()) if m else (0, 0, 0)
    col = [f"get {x} {k} {z}" for k in range(max(y - 6, 1), y + 2)]
    before = s.cmd(*col)
    t.join()
    ok(r["g"][0] == 0, "they see the message of the day and leave in peace", r["g"][1][-600:])
    after = s.cmd(*col)
    ok(before != after, "they dug a hole", before + after)
    ok(s.until(lambda: "ada left" in s.out(), 5) and "ada joined" in s.out(), "the log says who came and went")
    heard = b""
    try:
        while b := w.recv(65536):
            heard += b
    except OSError:
        pass
    w.close()
    ok(b"ada" in heard and b"break" in heard, "and `bcraft watch` hears it all", heard[-300:])
    key = s.cmd("host key")
    ok(s.stop() == 0, "it stops")
    s.start()
    ok(s.cmd(*col) == after, "the hole is there after a restart", s.cmd(*col))
    ok(key.startswith("ok ") and s.cmd("host key") == key and os.stat(f"{s.home}/server.key").st_mode & 0o77 == 0, "it is known by the same key, which only this user can read", key + s.cmd("host key"))
    s.stop()


def seeds():
    words = "old oak #3, ліс"
    s = Server(f"{TMP}/seed", "--seed", words)
    mine = s.cmd("seed")
    g = f"{TMP}/seedg"
    os.makedirs(g)
    p = subprocess.Popen([GAME, "--server", "--fresh", "--port", str(port()), "--seed", words], env={**ENV, "BLOODCRAFT_HOME": g, "BLOODCRAFT_SOCKET": f"{g}/server.sock"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    live.append(p)
    q = Server.__new__(Server)
    q.home = g
    q.until(lambda: q.cmd("seed").startswith("ok"), 15)
    ok(re.fullmatch(r"ok [1-9]\d*\n?", mine) and q.cmd("seed") == mine, "words as a seed give the same land here as in the game", f"{mine} and {q.cmd('seed')}")
    p.terminate()
    p.wait(60)
    s.stop()
    s.flags = []
    s.start()
    ok(s.cmd("seed") == mine and words in open(f"{s.home}/server.conf", encoding="utf8").read(), "they are kept in the settings, and the world opens again")
    code, said = s.once("--check", "--seed", "old elm")
    ok(code == 2 and "was made with seed" in said, "other words are refused for a world that exists", said)
    ok(s.once("--check", "--seed", mine.split()[1])[0] == 0, "and its number does as well as the words")
    s.stop()


def pair():
    a, b = Server(f"{TMP}/pa", "--seed", "1"), Server(f"{TMP}/pb", "--seed", "2")
    a.cmd("defblock only_a")
    ok("only_a" in a.cmd("blocks") and "only_a" not in b.cmd("blocks"), "two servers side by side keep to themselves")
    rs = []
    ts = [threading.Thread(target=lambda q=q: rs.append(guest(q.port, "wait 1")[0])) for q in (a, b)]
    [t.start() for t in ts]
    ok(a.until(lambda: "ada" in a.cmd("who") and "ada" in b.cmd("who"), 20), "and each has a guest at once")
    [t.join() for t in ts]
    a.stop(), b.stop()


def crash():
    s = Server(f"{TMP}/crash", "--mode", "creative", "--seed", "3", "--autosave-minutes", "0.1", "--when-empty", "run", "--backup-hours", "0")
    # Enough to make a save take a moment.
    t = threading.Thread(target=guest, args=(s.port, "wait 5"))
    t.start()
    s.until(lambda: "ada" in s.cmd("who"), 20)
    m = re.search(r"x=(-?\d+)\D+y=(-?\d+)\D+z=(-?\d+)", s.cmd("pos"))
    x0, z0 = int(m[1]), int(m[3])
    s.until(lambda: "error" not in s.cmd(f"fill {x0 - 60} 90 {z0 - 60} {x0 - 60} 90 {z0 - 60} bonestone", f"fill {x0 + 60} 90 {z0 + 60} {x0 + 60} 90 {z0 + 60} bonestone"), 5)
    said = s.cmd(*[f"fill {x0 + x} 90 {z0 + z} {x0 + x + 19} 119 {z0 + z + 19} bonestone" for x in range(-60, 60, 20) for z in range(-60, 60, 20)])
    t.join()
    s.cmd("save")
    size, hit, n = os.path.getsize(s.world()), 0, 8
    for k in range(n):
        s.cmd(f"defblock kept_{k}", "save", f"defblock late_{k}")
        # Struck down with a save under way, at a different point each time.
        s.p.stdin.write(b"save\n" * 9)
        s.p.stdin.flush()
        s.until(lambda: os.path.exists(s.world() + ".new"), 2)
        time.sleep(0.001 * k)
        hit += os.path.exists(s.world() + ".new")
        os.kill(s.pid(), signal.SIGKILL)
        s.p.wait(60)
        s.start()
        have = s.cmd("blocks")
        if any(f"kept_{q}" not in have for q in range(k + 1)) or os.path.getsize(s.world()) < size:
            return ok(False, "kill -9 during a save lost something older", s.out()[-800:])
    ok(size > 300000, f"{n} times kill -9 while saving {size // 1024} KB ({hit} in the middle of a write) lost nothing that was saved", said[:300])
    took = time.time()
    s.cmd("save")
    print(f"     that save takes {(time.time() - took) * 1000:.0f} ms to reach the disk", flush=True)
    s.stop()


def disk():
    """Saves and backups on a disk that takes seconds, while others go on asking."""
    if IMAGE:
        return
    so = f"{TMP}/slow.so"
    subprocess.run(["cc", "-shared", "-fPIC", "-O1", "-o", so, f"{ROOT}/tools/slow_disk.c"], check=True)
    s = Server(f"{TMP}/disk", env={"LD_PRELOAD": so, "SLOW_DISK": "1500", "SLOW_DISK_FROM": "4000", "BLOODCRAFT_SLOW": "400"})
    time.sleep(4)
    said, took, worst = {}, {}, 0.0

    def ask(n, line):
        t = time.time()
        said[n], took[n] = s.cmd(line), time.time() - t

    s.cmd("defblock slow_one")
    # The second comes while the first is being written, and the change between them must be in it.
    first = threading.Thread(target=ask, args=("save", "save"))
    first.start()
    time.sleep(0.4)
    s.cmd("defblock slow_two")
    rest = [threading.Thread(target=ask, args=(n, n.split("_")[0])) for n in ("save_2", "backup")]
    for t in rest:
        t.start()
    while any(t.is_alive() for t in [first, *rest]):
        t = time.time()
        s.cmd("who")
        worst = max(worst, time.time() - t)
        time.sleep(0.02)
    ok(said["save"].startswith("ok saved") and took["save"] > 1.4, f"save answers once it is on the disk ({took['save']:.1f} s on a slow one)", str((said, took)))
    if worst > 0.4:
        print("     " + "\n     ".join(l for l in s.out().splitlines() if l.startswith("slow ")), flush=True)
    ok(worst < 1.2, f"and nobody else waits for it ({worst * 1000:.0f} ms at most)", str((said, took, [l for l in s.out().splitlines() if l.startswith("slow ")])))
    s.stop(signal.SIGKILL)
    ok(said["save_2"].startswith("ok saved") and re.match(r"ok home-\S+", said["backup"]) and b"slow_two" in open(s.world(), "rb").read(), "a save asked for during another has what changed in between", str((said, took)))


def idle():
    s = Server(f"{TMP}/idle")
    time.sleep(11.5)
    s.cmd("backup")
    ok("nothing has changed" in s.cmd("backup"), "nothing is saved or copied twice while nobody is on")
    f = lambda: sum(map(int, open(f"/proc/{s.pid()}/stat").read().rsplit(")", 1)[1].split()[11:13]))
    t0, c0 = time.time(), f()
    time.sleep(10)
    use = (f() - c0) / os.sysconf("SC_CLK_TCK") / (time.time() - t0) * 100
    rss = int(re.search(r"VmRSS:\s+(\d+)", open(f"/proc/{s.pid()}/status").read())[1]) // 1024
    ok(use <= 0.5, f"with nobody on it uses {use:.2f}% of one core and {rss} MB")
    t = time.time()
    ok(guest(s.port, "wait 0.3")[0] == 0, f"and wakes for a guest")
    s.stop()


def busy():
    """Eight players while the server stands still for two seconds: nobody is pulled back, and it knows what it costs."""
    hold = f"{TMP}/hold"
    s = Server(f"{TMP}/busy", "--mode", "creative", "--seed", "7", env={"BLOODCRAFT_SLOW": "1000", "BLOODCRAFT_STALL": hold})
    p = subprocess.Popen([GAME, "--bot", "8", "--join", f"127.0.0.1:{s.port}"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**ENV, "BLOODCRAFT_HOME": f"{TMP}/bots"})
    live.append(p)
    ok(s.until(lambda: s.cmd("health").startswith("ok 8 "), 15), "eight players get in", s.cmd("health"))
    time.sleep(3)
    s.cmd("pace new")
    open(hold, "w").write("2")
    s.until(lambda: not os.path.exists(hold), 10)
    time.sleep(8)
    said = s.cmd("pace")
    p.terminate()
    pulled = sum(map(int, re.findall(r"(\d+) pulled back", p.communicate(timeout=60)[0])))
    # A busy machine holds the players' own program up as well, so one or two may be.
    ok(pulled < 5, f"a server held up for two seconds pulls {pulled} of eight players back", said)
    lost = float((re.search(r"since the start:.* stood still for ([\d.]+)", said) or [0, 0])[1])
    ok(lost >= 1.4, f"and says that it stood still for {lost} s", said)
    work = float((re.search(r"work: ([\d.]+) ms", said) or [0, 99])[1])
    ok(0 < work < 3, f"a step for eight players takes {work} ms of work", said)
    s.stop()


def fliers():
    """Eight at full sprint, each their own way over land the server hasn't got: their own games steer them, so nobody is pulled back."""
    s = Server(f"{TMP}/fliers", "--mode", "creative", "--seed", "7")
    p = subprocess.Popen([GAME, "--bot", "8", "--roam", "rush", "--join", f"127.0.0.1:{s.port}"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**ENV, "BLOODCRAFT_HOME": f"{TMP}/fliers-bots"})
    live.append(p)
    ok(s.until(lambda: s.cmd("health").startswith("ok 8 "), 15), "eight fliers get in", s.cmd("health"))
    time.sleep(12)
    p.terminate()
    pulled = sum(map(int, re.findall(r"(\d+) pulled back", p.communicate(timeout=60)[0])))
    # Whoever is still on foot when the crowd comes in may be.
    ok(pulled < 3, f"eight at full sprint are pulled back {pulled} times in all")
    s.stop()


def backups():
    s = Server(f"{TMP}/back", "--backups-kept", "3")
    s.cmd("defblock first")
    ok(s.cmd("backup").startswith("ok home-"), "backup keeps a copy")
    keep = sorted(os.listdir(f"{s.home}/backups"))[-1]
    s.cmd("defblock second", "backup")
    ok("stop" in s.once("--restore", keep)[1].lower() or s.once("--restore", keep)[0] == 1, "a running server's world can't be swapped under it")
    s.stop()
    code, said = s.once("--restore", keep)
    ok(code == 0, "restore works once it has stopped", said)
    s.start()
    ok("first" in s.cmd("blocks") and "second" not in s.cmd("blocks"), "and brings the old world back")
    for k in range(5):
        s.cmd(f"defblock more_{k}", "backup")
    ok(len(os.listdir(f"{s.home}/backups")) == 3, "only as many copies as asked for are kept", str(os.listdir(f"{s.home}/backups")))
    s.stop()
    open(s.world(), "r+b").truncate(os.path.getsize(s.world()) // 2)
    size = os.path.getsize(s.world())
    s.start(wait=False)
    ok(s.p.wait(60) == 1 and "damaged" in s.out() and os.path.getsize(s.world()) == size, "a damaged world stops the server instead of being replaced", s.out()[-500:])
    ok(s.once("--restore", "latest")[0] == 0, "and the newest copy puts it right")


def compile():
    # A stand-in compiler that misbehaves, so this takes seconds and needs no toolchain.
    home = f"{TMP}/comp"
    os.makedirs(f"{home}/plugins")
    os.makedirs(f"{home}/.blood/bin")
    with open(f"{home}/.blood/bin/blood", "w") as f:
        f.write('#!/bin/sh\ncase "$*" in *slow*) sleep 77777 & sleep 77777;; *greedy*) exec dd if=/dev/zero of=/dev/null bs=900M count=1;; esac\nexit 1\n')
    os.chmod(f"{home}/.blood/bin/blood", 0o755)
    for n in ("slow", "greedy"):
        open(f"{home}/plugins/{n}.blood", "w").write(f"namespace {n}\n")
    s = Server(home, "--compile-seconds", "5", "--compile-memory-mb", "256", "--when-empty", "run", env={"HOME": home, "BLOODCRAFT_PASSWORD": "opensesame"})
    mine = lambda: [q for q in os.listdir("/proc") if q.isdigit() and int(q) != os.getpid() and b"77777" in read(f"/proc/{q}/cmdline") and home.encode() in read(f"/proc/{q}/environ")]
    ok(s.until(lambda: re.search(r"greedy.*error[^\n]*(\n .*)*(memory|exhausted)", s.cmd("plugins")), 10), "a build that wants too much memory fails by itself", s.cmd("plugins"))
    s.until(mine, 5)
    given = [read(f"/proc/{q}/environ") for q in mine()]
    ok(given and not any(b"opensesame" in e for e in given), "and no build is handed the password")
    ok(s.until(lambda: "longer than 5 seconds" in s.cmd("plugins"), 15), "a build that never ends is stopped", s.cmd("plugins"))
    ok(s.until(lambda: not mine(), 3), "with everything it started")
    # The server is built against old kernel headers, and must know today's walls all the same.
    if b"landlock" in read("/sys/kernel/security/lsm"):
        ok(b"wall off" not in read(f"{home}/.build/plugins/greedy/build.log"), "builds are walled in", read(f"{home}/.build/plugins/greedy/build.log"))
    ok(s.cmd("health").startswith("ok") and s.stop() == 0, "and the server carries on")


def read(path):
    try:
        return open(path, "rb").read()
    except OSError:
        return b""


def solo(home, *lines, world="farm"):
    """Plays a world alone in a game with no window, runs commands there, and leaves."""
    env = {**ENV, "BLOODCRAFT_HOME": home, "BLOODCRAFT_SOCKET": f"{home}/server.sock"}
    g = subprocess.Popen([GAME, "--hidden", "100", "--solo", "--world", world, "--size", "320,200", "--radius", "3"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    live.append(g)
    s = Server.__new__(Server)
    s.home = home
    s.until(lambda: "ok" in s.cmd("get 0 0 0"), 20)
    said = s.cmd(*lines, "save")
    ok("ok saved" in said, f"a game alone runs {lines[0].split()[0]} and saves", said[-300:])
    g.terminate()
    g.wait(60)
    return said


def moves():
    os.makedirs(f"{TMP}/mine/worlds")
    solo(f"{TMP}/mine", "defblock made_at_home")
    os.makedirs(f"{TMP}/moved/worlds")
    shutil.copy(f"{TMP}/mine/worlds/farm.blood-world", f"{TMP}/moved/worlds/")
    s = Server(f"{TMP}/moved", "--world", "farm")
    ok("made_at_home" in s.cmd("blocks"), "a world played alone moves to a server by copying its file")
    s.cmd("defblock made_up_there")
    s.stop()
    shutil.copy(s.world("farm"), f"{TMP}/mine/worlds/")
    said = solo(f"{TMP}/mine", "blocks")
    ok("made_at_home" in said and "made_up_there" in said, "and back again", said[-300:])


def old():
    for f in sorted(os.listdir(f"{ROOT}/tests/saves")):
        home, world = f"{TMP}/{f}", f.split(".")[0]
        os.makedirs(f"{home}/worlds")
        shutil.copy(f"{ROOT}/tests/saves/{f}", f"{home}/worlds/")
        s = Server(home, "--world", world)
        ok("kept_from_before" in s.cmd("blocks"), f"a save from an older game ({world}) opens")
        ok(guest(s.port, "wait 0.3")[0] == 0 and s.stop() == 0, "and can be joined and saved")
        kept = os.listdir(f"{home}/backups")
        ok(read(s.world(world) + ".before") == read(f"{ROOT}/tests/saves/{f}") and f"{world}.blood-world.before" in s.out(), "the file as it was lies beside it, and the log says so", str(os.listdir(f"{home}/worlds")))
        ok(any(read(f"{home}/backups/{b}") == read(f"{ROOT}/tests/saves/{f}") for b in kept), "and the file as it was is in backups/", str(kept))
        s.start()
        ok("kept_from_before" in s.cmd("blocks"), "and what it became opens too")
        s.stop()
    # In a folder nobody may write to it stays as it is, and the log and `health` say why.
    home, was = f"{TMP}/locked", read(f"{ROOT}/tests/saves/before3.blood-world")
    os.makedirs(f"{home}/worlds")
    open(f"{home}/worlds/home.blood-world", "wb").write(was)
    s = Server(home)
    os.chmod(f"{home}/worlds", 0o555)
    said, how = s.cmd("save"), s.cmd("health")
    ok("can't be written to" in said and "can't be written to" in how, "an older world that can't be kept is not saved over, and the reason is told", (said, how))
    s.stop()
    os.chmod(f"{home}/worlds", 0o755)
    ok(os.listdir(f"{home}/worlds") == ["home.blood-world"] and read(f"{home}/worlds/home.blood-world") == was, "and it stays as it was", str(os.listdir(f"{home}/worlds")))
    # One from a version to come is left alone, and called what it is.
    raw = b"BLOODCRAFT9\n" + read(f"{ROOT}/tests/saves/before3.blood-world")[12:]
    os.makedirs(f"{TMP}/later/worlds")
    open(f"{TMP}/later/worlds/home.blood-world", "wb").write(raw)
    s = Server(f"{TMP}/later", wait=False)
    code, said = s.p.wait(60), s.out()
    ok(code != 0 and "newer version" in said and "damaged" not in said, "a save from a newer version is refused, with the reason", f"{code} {said}")
    ok(read(f"{TMP}/later/worlds/home.blood-world") == raw and os.listdir(f"{TMP}/later/worlds") == ["home.blood-world"], "and nothing is written over it", str(os.listdir(f"{TMP}/later/worlds")))


def crowd():
    s = Server(f"{TMP}/crowd")
    got, cs = [], []
    for _ in range(300):
        c = socket.socket()
        c.settimeout(3)
        try:
            c.connect(("127.0.0.1", s.port))
            cs.append(c)
        except OSError:
            c.close()
    for c in cs[:20]:
        try:
            got.append(len(c.recv(65536)))
        except OSError:
            pass
    ok(got and max(got) < 400, f"a stranger who says nothing is sent {max(got or [0])} bytes, once")
    ok(s.cmd("health").startswith("ok"), "300 silent connections don't stop the server answering")
    [c.close() for c in cs]
    ok(s.until(lambda: guest(s.port, "wait 0.2")[0] == 0, 15), "and once they are gone a guest gets in")
    s.stop()


def logs():
    s = Server(f"{TMP}/logs", "--log-file", "logs/server.log", "--log-megabytes", "1", "--logs-kept", "2")
    s.cmd("say kettle is on")
    ok(s.until(lambda: "kettle is on" in s.out(), 5), "what is said to everyone is in the log")
    for _ in range(18):
        s.cmd(*["say " + "x" * 180] * 1500)
        s.until(lambda: s.cmd("health"), 5)
    d = f"{s.home}/logs"
    have = {n: os.path.getsize(f"{d}/{n}") for n in sorted(os.listdir(d))}
    ok(set(have) == {"server.log", "server.log.1", "server.log.2"} and max(have.values()) < 1100000, "the log starts a new file at its size and keeps only so many", str(have))
    s.stop()
    ok("Saved" in open(f"{d}/server.log").read(), "and is written to the end")


def invite():
    if IMAGE:
        return  # The stand-in for tailcat needs Python, which old images lack.
    d = tempfile.mkdtemp(prefix="bcf", dir="/tmp")
    try:
        os.makedirs(f"{d}/tool/FAKE")
        os.makedirs(f"{d}/run", 0o700)
        shutil.copy(f"{ROOT}/tools/tailcat-fake", f"{d}/tool/tailcat")
        open(f"{d}/tool/FAKE/mode", "w").close()
        env = {"BLOODCRAFT_TAILCAT": f"{d}/tool/tailcat", "XDG_RUNTIME_DIR": f"{d}/run"}
        s = Server(f"{TMP}/far", "--invite-code", "yes", env=env)
        s.until(lambda: s.cmd("far code").startswith("ok tc"), 15)
        code = s.cmd("far code").split()[-1]
        ok(code.startswith("tc"), "a server opens by invite code", s.cmd("far") + s.out()[-400:])
        ok(s.until(lambda: "Open by invite code" in s.out(), 5) and code not in s.out(), "and says so without writing the code in the log")
        r = guest(code, "wait 0.3", env=env)
        ok(r[0] == 0, "a guest comes in by it", r[1][-400:])
        time.sleep(11)
        r = guest(code, "wait 0.3", env=env)
        ok(r[0] == 0, "and again when the world was resting", r[1][-400:])
        s.stop()
        s.start()
        s.until(lambda: s.cmd("far code").startswith("ok tc"), 15)
        again = s.cmd("far code")
        ok(again.split()[-1] == code, "the code is the same after a restart", f"{again} not {code}\n{s.out()[-600:]}")
        kept = [os.path.join(r, n) for r, _, ns in os.walk(f"{s.home}/far") for n in ns if n.endswith(".key")]
        ok(len(kept) == 1 and os.stat(kept[0]).st_mode & 0o77 == 0, "its key is in the server's folder, for this user only", str(kept))
        s.stop()
        s.env = {**env, "BLOODCRAFT_TAILCAT": "none"}
        s.start()
        ok(s.until(lambda: "No invite code" in s.out(), 5) and s.cmd("health").startswith("ok"), "without the helper it says so and still runs", s.out()[-400:])
        s.stop()
    finally:
        shutil.rmtree(d)


def end():
    for p in live:
        if p.poll() is None:
            p.kill()
            p.wait()
    shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    atexit.register(end)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    parts = [settings, play, seeds, pair, crash, disk, idle, busy, fliers, backups, compile, moves, old, crowd, logs, invite]
    if "--only" in sys.argv:
        parts = [p for p in parts if p.__name__ == sys.argv[sys.argv.index("--only") + 1]]

    def one(p):
        try:
            p()
        except BaseException as e:
            ok(False, p.__name__, f"{type(e).__name__}: {e}")
    ts = [threading.Thread(target=one, args=(p,)) for p in parts]
    [t.start() for t in ts]
    [t.join() for t in ts]
    end()
    sys.exit(1 if bad else 0)
