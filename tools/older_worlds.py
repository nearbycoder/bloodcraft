#!/usr/bin/env python3
"""Worlds from before the surface grew (0.2.0) and the underworld moved over: everything in them has to come along.

    tools/older_worlds.py                    opens tests/worlds/*.blood-world with this build and compares
    tools/older_worlds.py make FOLDER NAME   builds such a world with an unpacked older release and writes down what it says

Each world has a gate somebody walked through, and below it rails with a running train, vehicles, machines, a clock, a plot,
a waypoint, signs, crops, tame creatures, a companion where there were any, and a plugin's things. NAME.json.gz has every block
of it as the older game saw it, and its answers in words. People still read the old numbers below, so those must be equal.
"""
import ctypes, gzip, json, os, re, resource, shutil, signal, socket, subprocess, sys, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = f"{ROOT}/tests/worlds"
MOVED = 122880
LIBC = ctypes.CDLL(None)
BOX = [(x, y, z) for x in range(32784, 32864) for z in range(-8, 48) for y in range(57, 74)]
WILD = [(x, y, z) for x in range(32768, 32784) for z in range(16) for y in range(1, 127, 3)]
WORDS = ["stations", "gate", "waypoint", "plot list", "unit 32800 60 10", "unit 32802 60 10"]
bad = []


def ok(good, what, more=""):
    print(f"{'ok  ' if good else 'FAIL'} {what}{'' if good else ': ' + str(more)[:600]}", flush=True)
    if not good:
        bad.append(what)


class Game:
    """One game without a window, spoken to over its socket."""
    def __init__(s, home, program, folder, *options):
        s.home, s.sock = home, f"/tmp/older-{os.getpid()}-{os.path.basename(home)}.sock"
        if os.path.exists(s.sock):
            os.remove(s.sock)
        env = {**os.environ, "BLOODCRAFT_HOME": home, "BLOODCRAFT_SOCKET": s.sock}
        s.log = open(f"{home}/log", "ab")
        s.p = subprocess.Popen([program, "--script", "-", "--size", "640,360", "--solo", "--world", "old", "--radius", "4", *options], cwd=folder,
                               stdout=s.log, stderr=s.log, env=env, preexec_fn=lambda: (LIBC.prctl(1, signal.SIGKILL), signal.signal(signal.SIGXFSZ, signal.SIG_IGN)))
        if not s.until("waypoint", "ok", 100):
            s.p.kill()
            raise SystemExit("the game did not start: " + open(f"{home}/log").read()[-800:])

    def cmd(s, *lines):
        out = b""
        for i in range(0, len(lines), 1500):
            c = socket.socket(socket.AF_UNIX)
            c.settimeout(60)
            c.connect(s.sock)
            c.sendall("\n".join(lines[i:i + 1500]).encode())
            c.shutdown(1)
            while b := c.recv(65536):
                out += b
        return out.decode()

    def until(s, line, text, secs=20):
        end = time.time() + secs
        while time.time() < end and s.p.poll() is None:
            try:
                if text in s.cmd(line):
                    return True
            except OSError:
                pass
            time.sleep(0.1)
        return False

    def blocks(s, cells, by=0):
        return [a.removeprefix("ok ") for a in s.cmd(*[f"get {x + by} {y} {z}" for x, y, z in cells]).splitlines()]

    def quit(s, save=True):
        if save:
            s.cmd("save")
        s.p.terminate()
        s.p.wait(60)

    def walk(s, x, y, z, to):
        """Through the gate whose opening begins at (x, y, z), once its far side is ready."""
        for side in (-1.6, 2.6):
            s.cmd(f"tp {x + 0.5} {y + 0.1} {z + side}")
            time.sleep(1.5)
            s.cmd(f"fill {x} {y - 1} {z - 4} {x} {y - 1} {z - 1} bonestone", f"fill {x} {y - 1} {z + 1} {x} {y - 1} {z + 4} bonestone", f"tp {x + 0.5} {y + 0.1} {z + side}")
            s.cmd("drive land", f"drive aim {x + 0.5} {y + 1.6} {z + 0.5}", "drive until 20 beyond = ready", "drive tap w 1.2")
            if s.until("realm", f"ok {to}", 12):
                s.cmd("drive land")
                s.until("drive", "ok idle", 20)
                return True
        return False


def short(blocks):
    """[name, how many in a row] ..."""
    out = []
    for b in blocks:
        if out and out[-1][0] == b:
            out[-1][1] += 1
        else:
            out.append([b, 1])
    return out


def long(runs):
    return [b for b, n in runs for _ in range(n)]


def make(folder, name):
    folder = os.path.abspath(folder)
    home = tempfile.mkdtemp(prefix="older-", dir="/tmp")
    os.makedirs(f"{home}/plugins")
    shutil.copytree(f"{folder}/plugins/arcana", f"{home}/plugins/arcana")
    shutil.copy(f"{folder}/plugins/foundry.blood", f"{home}/plugins/")
    for d in ("sdk", "prebuilt"):
        os.symlink(f"{folder}/{d}", f"{home}/{d}")
    program = next(p for p in (f"{folder}/bin/bloodcraft", f"{folder}/Bloodcraft") if os.path.exists(p))
    g = Game(home, program, folder, "--fresh", "--creative", "--seed", "4242")
    ok(g.until("plugins", "arcana v1: running", 60) and g.until("plugins", "foundry v1: running", 60), "its plugins run", g.cmd("plugins"))
    g.cmd("rule time 0.3", "tp 60 90 20")
    time.sleep(2)
    g.cmd("fill 50 80 10 74 80 30 bonestone", "fill 50 81 10 74 92 30 air", "gate 60 81 20 needle Under Way", "set 57 81 20 ribplank_sign", "sign 57 81 20 Way|down")
    ok(g.walk(60, 81, 20, "under"), "somebody walks down through the gate")
    g.cmd("tp 32810 60 20")
    time.sleep(3)
    g.cmd("fill 32790 58 0 32850 58 40 bonebrick", "fill 32790 59 0 32850 72 40 air", "fill 32790 59 0 32850 59 40 nacre_tile", "tp 32810 60.2 20")
    g.cmd("set 32800 60 5 ribplank_sign", "sign 32800 60 5 Deep|Home", "waypoint add Hearth 32810 60 20 color=ff8800", "plot add cellar 12")
    g.cmd("rail 32795 60 30 to 32840 60 30 powered", "set 32800 60 31 station", "set 32836 60 31 station", "station 32800 60 31 Mill", "station 32836 60 31 Quarry", "set 32818 60 31 signal_post", "set 32797 60 31 thrumstone")
    g.cmd("park heartwagon 32805 60 30", "park hodcart 32806 60 30", "park hodcart 32807 60 30", "park palanquin 32815 60 8", "park rindskiff 32820 60 8")
    wagon = [v.split()[0] for v in g.cmd("vehicles").splitlines() if "wagon" in v]
    g.cmd(f"couple {wagon[0]}", f"couple {wagon[0]}", "put 32805 60 30 coal 9")
    train = g.cmd("trains").splitlines()[1].split()[0]
    g.cmd(f"route {train} Mill 5, Quarry 5", f"run {train}")
    g.cmd("set 32800 60 10 forge", "put 32800 60 10 iron_ore 12", "put 32800 60 10 coal 9", "set 32802 60 10 coffer", "put 32802 60 10 gold_ore 33", "set 32804 60 10 cook_pot")
    g.cmd("set 32806 60 10 bone_lever", "set 32807 60 10 nerve", "set 32808 60 10 nerve", "set 32809 60 10 pulse_lamp", "set 32806 60 12 heart_clock:up", "set 32807 60 12 nerve")
    g.cmd("set 32812 60 14 sinewheat_2", "set 32814 60 14 sapling_ribwood", "spawn wend 32812 60 20 3", "tame 14", "drop 32822 64 22 coalclot 5", "bestow sunshard front")
    g.cmd("set 32830 60 14 belt", "set 32831 60 14 belt", "set 32832 60 14 belt", "set 32833 60 14 coffer", "drop 32830.5 60.6 14.5 coal 3", "companion ivo call")
    if g.until("companion", "ivo at", 10):    # 0.1.0 had none
        g.cmd("tp 32840 60 20", "companion ivo sethome")    # where whoever says it stands
    # Two of a plugin's glyphs, placed by hand, since it writes down where whoever placed them did.
    g.cmd("tp 32810.5 60.02 20.5", "give glyph_way 4", "drive aim 32812.5 60 20.5", "drive click right", "drive aim 32810.5 60 23.5", "drive click right")
    ok(g.until("get 32810 60 23", "glyph_way", 20), "and leaves two ways of a plugin's", g.cmd("drive", "pos"))
    time.sleep(2)
    g.cmd("save")
    said = {"seed": 4242, "vehicles": g.cmd("vehicles"), "trains": g.cmd("trains"), "pets": g.cmd("pets"), "companion": g.cmd("companion"), "words": {w: g.cmd(w) for w in WORDS}, "box": short(g.blocks(BOX)), "wild": short(g.blocks(WILD))}
    ok(len(long(said["box"])) == len(BOX) and len(long(said["wild"])) == len(WILD), "every block of it is written down")
    g.quit()
    shutil.copy(f"{home}/worlds/old.blood-world", f"{HERE}/{name}.blood-world")
    shutil.copy(f"{home}/player.id", f"{HERE}/{name}.id")
    open(f"{HERE}/{name}.json.gz", "wb").write(gzip.compress(json.dumps(said, separators=(",", ":")).encode(), 9, mtime=0))
    shutil.rmtree(home)


def home_of(name, tag):
    home = tempfile.mkdtemp(prefix=f"older-{tag}-", dir="/tmp")
    os.makedirs(f"{home}/worlds")
    shutil.copy(f"{HERE}/{name}.blood-world", f"{home}/worlds/old.blood-world")
    shutil.copy(f"{HERE}/{name}.id", f"{home}/player.id")
    return home


def moved(line):
    return re.sub(r"\b32(\d{3})\b", lambda m: str(int(m[0]) + MOVED), line)


def places(text):
    """The kinds of things in a list with their y and z, and their x to within the length of the hall: they go on moving."""
    return sorted("+".join(sorted(next(w for w in l.split() if not re.fullmatch(r"[-\d.]+", w) and "=" not in w and w not in ("running", "waiting", "lost", "stopped")).split("+"))) for l in text.splitlines()[1:]), [int(x) for x in re.findall(r"\b(\d{5,6}) \d+ -?\d+", text)]


def comes_along(name):
    was, raw = json.loads(gzip.open(f"{HERE}/{name}.json.gz").read()), open(f"{HERE}/{name}.blood-world", "rb").read()
    home = home_of(name, "whole")
    file = f"{home}/worlds/old.blood-world"
    g = Game(home, f"{ROOT}/.build/bloodcraft", ROOT, "--creative")
    time.sleep(2)
    # A clock and what it drives go on beating.
    beats = lambda b: re.sub(r"(heart_clock|nerve|pulse_lamp|station|signal_post|pulserail|thrumstone)\w*(:\S+)?$", r"\1", b)
    for what, cells, then in (("built", BOX, was["box"]), ("wild", WILD, was["wild"])):
        now, then = g.blocks(cells, MOVED), long(then)
        off = [(p, a, b) for p, a, b in zip(cells, then, now) if beats(a) != beats(b)]
        ok(len(now) == len(cells) and not off, f"{name}: every {what} block below is where it was, {len(cells)} of them", f"{len(off)} differ, {off[:6]}")
    for w, then in was["words"].items():
        now = g.cmd(moved(w))
        ok(now == then, f"{name}: `{w}` says the same", f"{then!r} became {now!r}")
    for w in ("vehicles", "pets", "trains"):
        (kinds, xs), (then, _) = places(g.cmd(w)), places(was[w])
        ok(kinds == then and xs and all(32700 < x < 32900 for x in xs), f"{name}: its {w} are all there", f"{was[w]!r} became {kinds} {xs}")
    if "ivo at" in was["companion"]:
        ok("ivo at 328" in g.cmd("companion"), f"{name}: a companion is there", g.cmd("companion"))
        g.cmd("companion ivo home")
        ok(g.until("companion ivo", "at 32840 60 ", 25), f"{name}: and finds the home it was given", g.cmd("companion ivo"))
    ok(open(file, "rb").read() == raw and not os.path.exists(file + ".before"), f"{name}: opening it writes nothing")
    ok(g.walk(32775 + MOVED, 43, 2, "surface"), f"{name}: the gate below still leads up", g.cmd("gate", "pos"))
    x, z = [float(v) for v in re.search(r"x=(-?\d+) .*z=(-?\d+)", g.cmd("pos")).groups()]
    ok(abs(x - 60) < 6 and abs(z - 20) < 6, f"{name}: to the one it was built from", (x, z))
    ok(g.walk(60, 81, 20, "under"), f"{name}: and that one leads down again", g.cmd("gate", "pos"))
    x = float(re.search(r"x=(-?\d+)", g.cmd("pos"))[1])
    ok(abs(x - 32775) < 8 and g.cmd("gate").startswith("ok 2\n"), f"{name}: to the same gate as before, and no new one grew", (x, g.cmd("gate")))
    ok(g.until("save", "ok saved", 5) and g.until("pos", "ok", 5), f"{name}: it can be saved")
    time.sleep(1)
    new = open(file, "rb").read()
    ok(open(file + ".before", "rb").read() == raw, f"{name}: the file as it was lies beside it")
    kept = re.findall(rb"arcana\.glyph:(\d+)(:\d+:\d+)", raw)
    ok(len(kept) == 2 and re.findall(rb"arcana\.glyph:(\d+)(:\d+:\d+)", new) == [(b"%d" % (int(x) + MOVED), rest) for x, rest in kept], f"{name}: what a plugin kept about places moved with them")
    g.quit()
    now = open(file, "rb").read()
    g = Game(home, f"{ROOT}/.build/bloodcraft", ROOT, "--creative")
    again = {w: g.cmd(w) for w in ("gate", "plot list", "waypoint")}
    ok(now[:11] == b"BLOODCRAFT6" and all(again[w] == was["words"][w] for w in again), f"{name}: and it opens again as it was left", (now[:12], again, was["words"]))
    g.quit()
    ok(sorted(os.listdir(f"{home}/worlds"))[:2] == ["old.blood-world", "old.blood-world.before"] and not os.path.exists(file + ".before2"), f"{name}: the older file is kept once", os.listdir(f"{home}/worlds"))
    shutil.rmtree(home)


def cut_off(name):
    """Killed at every step the first save takes on the disk, either file is whole, and nothing is lost."""
    raw = open(f"{HERE}/{name}.blood-world", "rb").read()
    fine, news = True, 0
    home = home_of(name, "cut")
    file = f"{home}/worlds/old.blood-world"
    for k in range(6):
        for f in os.listdir(f"{home}/worlds"):
            os.remove(f"{home}/worlds/{f}") if os.path.isfile(f"{home}/worlds/{f}") else shutil.rmtree(f"{home}/worlds/{f}")
        open(file, "wb").write(raw)
        g = Game(home, f"{ROOT}/.build/bloodcraft", ROOT, "--creative")
        look = lambda: tuple((e.name, quiet(lambda: e.stat().st_size), quiet(lambda: e.stat().st_mtime_ns)) for e in sorted(os.scandir(f"{home}/worlds"), key=lambda e: e.name))
        seen, end = [look()], time.time() + 5
        t = threading.Thread(target=lambda: quiet(lambda: g.cmd("save")))
        t.start()
        while len(seen) <= k and time.time() < end:
            now = look()
            if now != seen[-1]:
                seen.append(now)
        g.p.kill()
        g.p.wait()
        t.join()
        now = open(file, "rb").read()
        if now != raw:
            news += 1
            fine = fine and now[:11] == b"BLOODCRAFT6" and open(file + ".before", "rb").read() == raw
    ok(fine, f"{name}: killed in the middle of its first save, it is whole each time ({news} of 6 had got as far as the new file)")
    g = Game(home, f"{ROOT}/.build/bloodcraft", ROOT, "--creative")
    ok(g.cmd("gate").startswith("ok 2\n"), f"{name}: and what the last one left opens", g.cmd("gate"))
    g.quit()
    shutil.rmtree(home)


def in_trouble(name):
    """A disk without room, or a folder nobody may write to: the old world stays as it is, nothing half written lies about, the
    player hears why, and once it is over the world is saved after all. Also whoever leaves at once has the old file kept."""
    raw = open(f"{HERE}/{name}.blood-world", "rb").read()
    home = home_of(name, "stuck")
    folder, file = f"{home}/worlds", f"{home}/worlds/old.blood-world"
    alone = lambda: open(file, "rb").read() == raw and [f for f in os.listdir(folder) if ".blood-world" in f] == ["old.blood-world"]
    g = Game(home, f"{ROOT}/.build/bloodcraft", ROOT, "--creative")
    g.cmd("drive shot told", "drive expect see old.blood-world.before")
    g.until("drive", "ok idle", 20)
    ok(g.cmd("drive").startswith("ok idle 0"), f"{name}: the player is told what became of their world, and where the old file is", g.cmd("drive"))
    full = lambda n: resource.prlimit(g.p.pid, resource.RLIMIT_FSIZE, (n, resource.RLIM_INFINITY))
    full(len(raw) // 2)
    said = g.cmd("save")
    ok("The disk is full" in said and alone(), f"{name}: without room for the copy nothing changes, and the game says why", (said, os.listdir(folder)))
    full(resource.RLIM_INFINITY)
    os.chmod(folder, 0o555)
    said = g.cmd("save")
    ok("can't be written to" in said and alone(), f"{name}: the same in a folder that can't be written to", (said, os.listdir(folder)))
    # Leaving now loses what was done since, never the world.
    g.quit(False)
    ok(alone(), f"{name}: and after leaving like that", os.listdir(folder))
    os.chmod(folder, 0o755)
    g = Game(home, f"{ROOT}/.build/bloodcraft", ROOT, "--creative")
    g.quit(False)
    now = open(file, "rb").read()
    ok(now[:11] == b"BLOODCRAFT6" and os.path.exists(file + ".before") and open(file + ".before", "rb").read() == raw, f"{name}: whoever leaves at once has the old file kept too", (now[:12], os.listdir(folder)))
    shutil.rmtree(home)


def quiet(f):
    try:
        return f()
    except OSError:
        pass


if __name__ == "__main__":
    if sys.argv[1:2] == ["make"]:
        make(sys.argv[2], sys.argv[3])
    else:
        names = sorted(f[:-12] for f in os.listdir(HERE) if f.endswith(".blood-world"))
        jobs = [threading.Thread(target=f, args=(n,)) for n in names for f in (comes_along, cut_off, in_trouble)]
        for j in jobs:
            j.start()
        for j in jobs:
            j.join()
        ok(len(names) > 0, "there are older worlds to open")
    sys.exit(1 if bad else 0)
