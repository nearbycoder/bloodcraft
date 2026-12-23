#!/usr/bin/env python3
"""A long run with no window: one host, plugins, guests that wander, dig, build and talk, and a few
dozen creatures. Watches memory, how far the server's clock falls behind, how long questions take,
and anything printed.

    tools/soak.py [MINUTES] [GUESTS] [--server]     20 minutes and 3 guests unless you say otherwise; with --server
                                                    the host has no picture to draw
"""
import os, random, shutil, signal, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from play import GAME, Game, ROOT

headless = "--server" in sys.argv
sys.argv = [a for a in sys.argv if a != "--server"]
mins = float(sys.argv[1]) if len(sys.argv) > 1 else 20
guests = int(sys.argv[2]) if len(sys.argv) > 2 else 3
port = str(25600 + os.getpid() % 300)


def rss(pid):
    for l in open(f"/proc/{pid}/status"):
        if l.startswith("VmRSS"):
            return int(l.split()[1]) / 1024
    return 0


def turns(pid):
    """Seconds the main thread has worked, and seconds it stood ready while others had the processor."""
    a = open(f"/proc/{pid}/task/{pid}/schedstat").read().split()
    return int(a[0]) / 1e9, int(a[1]) / 1e9


def errands(seed):
    """An endless-enough afternoon for a guest."""
    r = random.Random(seed)
    out = ["wait 2"]
    for i in range(int(mins * 45) + 20):
        out += [f"move {r.randint(-900, 900)} {r.randint(-60, 60)}", "hold w", f"wait {r.uniform(.5, 2.5):.2f}", "tap space", "free w"]
        out += r.choice([["move 0 300", "press left", "wait 1.5", "release left", "move 0 -300"], ["tap 1", "move 0 250", "click right", "move 0 -250"],
                         ["tap e", "wait 0.4", "tap e"], ["tap t", "wait 0.1", f"type step {i}", "tap enter"], ["wait 1"], ["tap q"]])
    return "\n".join(out)


me = f"soak{os.getpid()}-"
g = Game(me + "host", "--port", port, "--name", "host", *(["--server"] if headless else []), size="640,360")
for p in os.listdir(f"{ROOT}/plugins"):
    if p.endswith(".blood"):
        shutil.copy(f"{ROOT}/plugins/{p}", f"{g.home}/plugins/{p}")
g.cmd("rule day_length 120", "say soak begins")
bots = []
for i in range(guests):
    home = f"{ROOT}/.build/play/{me}{i}"
    shutil.rmtree(home, ignore_errors=True)
    os.makedirs(home)
    open(f"{home}/bot.play", "w").write(errands(i))
    bots.append(subprocess.Popen([GAME, "--join", f"127.0.0.1:{port}", "--name", f"bot{i}", "--script", f"{home}/bot.play", "--size", "320,200", "--radius", "5"],
                                 env={**os.environ, "BLOODCRAFT_HOME": home, "BLOODCRAFT_SOCKET": f"/tmp/bcsoak-{os.getpid()}-{i}.sock"}, stdout=open(f"{home}/log", "w"), stderr=subprocess.STDOUT))
start, rows, bad, clock = time.time(), [], [], []
kinds = g.cmd("kinds").split()[1:]
every = max(5, mins * 60 / 40)
at, spent = time.time(), turns(g.p.pid)
print(f"{'min':>5} {'host MB':>8} {'guest MB':>9} {'answer ms':>9} {'clock':>6} {'work':>5} {'queue':>5} creatures  who", flush=True)
try:
    while time.time() - start < mins * 60:
        time.sleep(every)
        if g.p.poll() is not None:
            bad.append(f"the host died: {g.tail()}")
            break
        slow = 0
        for _ in range(20):
            t = time.time()
            s = g.stats()
            slow = max(slow, (time.time() - t) * 1000)
        now = (time.time(), int(s["day"]) + float(s["time"].rstrip("%")) / 100)
        # Days that passed for the server against days that passed for us.
        # The clock is only given in hundredths of a day, so look back over a few readings.
        clock.append(now)
        old = clock[max(0, len(clock) - 6)]
        rate = (now[1] - old[1]) * 120 / (now[0] - old[0]) if len(clock) > 5 else 1
        for i, b in enumerate(bots):
            if b.poll() not in (None, 0, 1) or (b.poll() is not None and time.time() - start < mins * 50):
                bad.append(f"bot{i} left early with {b.poll()}: {open(f'{ROOT}/.build/play/{me}{i}/log').read()[-300:]}")
                bots[i] = subprocess.Popen(["sleep", "99999"])
        was, before, at, spent = at, spent, time.time(), turns(g.p.pid)
        work, queue = [(b - a) / (at - was) for a, b in zip(before, spent)]
        rows.append((rss(g.p.pid), slow, rate, work, queue))
        print(f"{(time.time() - start) / 60:5.1f} {rows[-1][0]:8.0f} {max([rss(b.pid) for b in bots if b.poll() is None] or [0]):9.0f} {slow:9.1f} {rate:6.2f} {work:5.0%} {queue:5.0%} {s['creatures']:>9}  {g.cmd('who').strip()[3:]}", flush=True)
        if random.random() < 0.5 and int(s["creatures"]) < 80:
            g.cmd(("as bot0 " if headless else "") + f"spawn {random.choice(kinds)} ~8 ~6 ~8 3")
        if random.random() < 0.2:
            g.cmd("save")
finally:
    for b in bots:
        b.kill()
    for b in bots:
        b.wait()
    plugs = [l for l in g.cmd("plugins").splitlines() if l.startswith("==")] if g.p.poll() is None else []
    if headless:    # as Ctrl+C does, which also saves
        g.p.send_signal(signal.SIGINT)
        try:
            code = g.p.wait(20)
        except subprocess.TimeoutExpired:
            g.p.kill()
            code = "no answer to Ctrl+C"
    else:
        code = g.quit()
bad += [l for l in plugs if "running" not in l]
if code != 0:
    bad.append(f"the host ended with {code}")
bad += [l for l in open(f"{g.home}/log").read().splitlines() if any(w in l.lower() for w in ("error", "trap", "panic", "damaged", "could not"))][:10]
half = rows[len(rows) // 2:]
if len(half) > 3:
    grow = (half[-1][0] - half[0][0]) / max(1e-6, (len(half) - 1) * every / 60)
    whole = (clock[-1][1] - clock[0][1]) * 120 / (clock[-1][0] - clock[0][0])
    work = sum(r[3] for r in rows) / len(rows)
    print(f"memory in the second half: {grow:+.2f} MB a minute; worst answer {max(r[1] for r in rows):.0f} ms; clock over the whole run {whole:.2f}, main thread at work {work:.0%} of the time")
    if grow > 4 and mins >= 10:    # before that, guests are still seeing new land
        bad.append(f"memory grows {grow:.1f} MB a minute")
    if whole < 0.95:
        bad.append("the server fell behind real time" + (", waiting for something other than its own work: see how busy the graphics chip is" if work < 0.5 else ""))
for b in bad:
    print("FAIL", b)
if not bad:
    for d in [g.home] + [f"{ROOT}/.build/play/{me}{i}" for i in range(guests)]:
        shutil.rmtree(d, ignore_errors=True)
print("SOAKED" if not bad else f"{len(bad)} problems")
sys.exit(1 if bad else 0)
