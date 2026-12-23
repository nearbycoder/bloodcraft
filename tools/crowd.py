#!/usr/bin/env python3
"""How a real server does with a crowd: bots join it over this computer's own network, and it says how long its steps take.

    tools/crowd.py 32                        32 players wandering near spawn, for half a minute
    tools/crowd.py 32 --roam apart           .. well away from each other;  --roam fly: into new land for good;  --roam rush: as fast as anyone can
    tools/crowd.py 32 --secs 40 --core 5     .. with the server on one core only
    tools/crowd.py 32 --share 33             .. and allowed only a third of it, as a stand-in for a slow machine
    tools/crowd.py 32 --run "spawn loper 5 70 5" ..   lines for its console once everyone is in; {n} counts --times
    tools/crowd.py 32 --world FILE           with a copy of that world

Prints one line of numbers and what `bcraft pace` says. Every program started here is stopped again.
"""
import argparse, json, os, re, shutil, signal, subprocess, sys, tempfile, time

sys.argv, given = [sys.argv[0]], sys.argv[1:]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import server_test as t

p = argparse.ArgumentParser()
p.add_argument("n", type=int)
p.add_argument("--roam", default="")
p.add_argument("--secs", type=float, default=30)
p.add_argument("--settle", type=float, default=0, help="seconds to wait after everyone is in, before counting")
p.add_argument("--core", type=int)
p.add_argument("--share", type=int)
p.add_argument("--run", action="append", default=[])
p.add_argument("--times", type=int, default=1)
p.add_argument("--creatures", type=int, default=0, help="this many, around the players")
p.add_argument("--works", type=int, default=0, help="this many yards with machines, belts, a train, crops and running water")
p.add_argument("--world")
p.add_argument("--mode", default="creative")
p.add_argument("--save", action="store_true", help="save half way through")
p.add_argument("--rows", action="store_true", help="the pace every ten seconds as well")
o = p.parse_args(given)

home = tempfile.mkdtemp(prefix="bcc-")
if o.world:
    os.makedirs(f"{home}/worlds")
    shutil.copy(o.world, f"{home}/worlds/home.blood-world")
argv = t.Server.argv
if o.share:
    t.Server.argv = lambda s, *f: ["systemd-run", "--user", "--scope", "-q", "-p", f"CPUQuota={o.share}%", "-p", "CPUQuotaPeriodSec=10ms", *argv(s, *f)]
s = t.Server(home, "--mode", o.mode, "--max-players", "200", "--seed", "7", env={"BLOODCRAFT_SLOW": "100"})
pid = s.p.pid
if o.core is not None:
    os.sched_setaffinity(pid, {o.core})
bots = []


def used():
    a = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
    return (int(a[11]) + int(a[12])) / os.sysconf("SC_CLK_TCK")


def places():
    """Where everyone is."""
    return [(q["x"], q["y"], q["z"]) for q in json.loads(s.cmd("query players").strip().removeprefix("ok "))["players"]]


def creatures(n):
    at = places() or [(0, 70, 0)]
    kinds = ["loper", "clot", "lank", "loper", "lank"]
    return [f"spawn {kinds[k % 5]} {int(at[k % len(at)][0]) + k % 7 * 5 - 15} {int(at[k % len(at)][1]) + 3} {int(at[k % len(at)][2]) + k % 5 * 6 - 12}" for k in range(n)]


def yard(k, x, y, z):
    """A platform in the air with 24 mills fed by belts, a train going round between two stations, 300 crops and four falls."""
    x, z = x + k % 4 * 34 - 51, z + k // 4 * 34 - 17
    l = [f"fill {x} {y} {z} {x + 31} {y} {z + 31} bonestone", f"hollow {x} {y + 1} {z} {x + 31} {y + 2} {z + 31} bonestone", f"fill {x + 1} {y + 1} {z + 1} {x + 30} {y + 2} {z + 30} air"]
    for q in range(12):
        a, b = x + 2 + q * 2, y + 1
        l += [f"set {a} {b} {z + 2} crate", f"put {a} {b} {z + 2} loam 99", f"set {a} {b} {z + 3} arm", f"side {a} {b} {z + 3} south out", f"set {a} {b} {z + 4} mill", f"fill {a} {b} {z + 5} {a} {b} {z + 8} belt", f"set {a} {b} {z + 9} crate"]
        l += [f"set {a} {b + 1} {z + 4} mill", f"put {a} {b} {z + 4} loam 90", f"put {a} {b + 1} {z + 4} loam 90"]
    l += [f"fill {x + 2} {y} {z + 11} {x + 28} {y} {z + 21} loam"] + [f"crop oxbarley {x + 2 + c} {y + 1} {z + 11 + d} 0" for c in range(0, 27, 2) for d in range(0, 11, 2)]
    l += [f"set {x + 4 + 7 * c} {y + 9} {z + 24} lymph" for c in range(4)]
    l += [f"line {x + 2} {y + 1} {z + 28} {x + 29} {y + 1} {z + 28} spinerail", f"set {x + 4} {y + 1} {z + 29} station", f"station {x + 4} {y + 1} {z + 29} A{k}", f"set {x + 27} {y + 1} {z + 29} station", f"station {x + 27} {y + 1} {z + 29} B{k}", f"park heartwagon {x + 10} {y + 1.1} {z + 28.5}", f"park pewcart {x + 11.5} {y + 1.1} {z + 28.5}"]
    return l


YARDS = ["defblock crate", "defmachine crate in=9", "defblock mill", "defmachine mill in=1 out=1", "defprocess mill bonestone 1 = loam 1 secs=1", "defblock belt shape=rig", "defbelt belt rate=4", "defblock arm shape=rig", "defmachine arm arm=1 grip=1 in=1"]


def memory(what="VmRSS"):
    return int(re.search(what + r":\s+(\d+)", open(f"/proc/{pid}/status").read())[1]) / 1024


try:
    each = 16
    for k in range(0, o.n, each):
        out = open(f"{home}/bots{k}", "wb")
        bots.append(subprocess.Popen([t.GAME, "--bot", str(min(each, o.n - k)), "--join", f"127.0.0.1:{s.port}", *(["--roam", f"{o.roam}:{k}"] if o.roam else [])], stdout=out, stderr=out, env={**t.ENV, "BLOODCRAFT_HOME": f"{home}/b{k}"}))
        time.sleep(0.2)
    here = lambda: int((re.search(r"ok (\d+) of", s.cmd("health")) or [0, 0])[1])
    start = time.time()
    while here() < o.n and time.time() - start < 60:
        time.sleep(0.2)
    print(f"{here()} of {o.n} in after {time.time() - start:.0f} s", flush=True)
    lines = creatures(o.creatures)
    if o.works:
        x, y, z = (int(v) for v in places()[0])
        lines += YARDS + [l for k in range(o.works) for l in yard(k, x, 96, z)]
    lines += [l.replace("{n}", str(k)) for k in range(o.times) for l in o.run]
    for k in range(0, len(lines), 50):
        said = s.cmd(*lines[k:k + 50])
        wrong = [f"{a}: {b}" for a, b in zip(lines[k:k + 50], said.splitlines()) if b.startswith("error")]
        if wrong:
            print(len(wrong), "refused, such as", wrong[0])
    if o.works:
        ids = re.findall(r"^(?:ok )?(\d+)", s.cmd("trains"), re.M)
        print("trains", ids, s.cmd(*[f"run {i}" for i in ids]).split("\n")[:2])
    time.sleep(o.settle)
    s.cmd("pace new")
    c0, w0 = used(), time.time()
    while time.time() - w0 < o.secs:
        time.sleep(min(60 if o.secs > 300 else 10, max(0.1, o.secs - (time.time() - w0))))
        if o.save and time.time() - w0 > o.secs / 2:
            o.save = False
            s.cmd("save")
        if o.rows:
            print(f"-- {time.time() - w0:.0f} s, {memory():.0f} MB", "; ".join(s.cmd("pace").splitlines()[1:4]), flush=True)
    secs = time.time() - w0
    core = (used() - c0) / secs * 100
    said = s.cmd("pace")
    pulled = sum(int(x) for b in range(0, o.n, each) for x in re.findall(r"(\d+) pulled", open(f"{home}/bots{b}").read()))
    drops = sum(int((re.findall(r"(\d+) drops", open(f"{home}/bots{b}").read()) or [0])[-1]) for b in range(0, o.n, each))
    print(f"players {here()}, roam {o.roam or 'near'}: {core:.0f}% of a core, {memory():.0f} MB (at most {memory('VmHWM'):.0f}), pulled back {pulled} times, {drops} drops")
    print(said)
    slow = [l for l in s.out().splitlines() if l.startswith("slow")]
    print(f"{len(slow)} turns over 100 ms" + "".join("\n  " + l for l in slow[-4:]))
finally:
    for b in bots:
        b.send_signal(signal.SIGTERM)
    for b in bots:
        b.wait(20)
    if s.p.poll() is None:
        s.stop()
    shutil.rmtree(home)
    shutil.rmtree(t.TMP)
