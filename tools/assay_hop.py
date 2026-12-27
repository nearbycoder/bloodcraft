#!/usr/bin/env python3
"""Two servers, one plain and one with plugins/assay, and a player with an untouched game who walks from the
first to the second through a gate, uses what is there, and goes back.

    python3 tools/assay_hop.py [PORT] [many]     exit 1 if a step fails; pictures land in .build/assayhop/ann/shots

While ann is there the plugin is edited, then taken away and brought back, and a second player joins late.
With `many` the second server has six thousand more blocks instead, a color each, and she looks at a wall of them.
"""
import colorsys, os, shutil, signal, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = int(sys.argv[1]) if len(sys.argv) > 1 else 25761
HOME, GAME, TOOL = f"{ROOT}/.build/assayhop", f"{ROOT}/.build/bloodcraft", f"{ROOT}/.build/bcraft"
running, BEGAN, bad = [], time.time(), 0


def env(who): return {**os.environ, "BLOODCRAFT_HOME": f"{HOME}/{who}", "BLOODCRAFT_SOCKET": f"/tmp/bcah-{os.getpid()}-{who}"}
def start(who, *args):
    os.makedirs(f"{HOME}/{who}", exist_ok=True)
    p = subprocess.Popen([GAME, *args], cwd=ROOT, env=env(who), stdout=open(f"{HOME}/{who}/log", "w"), stderr=subprocess.STDOUT)
    running.append(p)
    return p
def ask(who, line):
    try: r = subprocess.run([TOOL, "-"], input=line + "\n", env=env(who), capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired: return "error: no answer"
    return (r.stdout + r.stderr).strip()
def log(who): return open(f"{HOME}/{who}/log").read()
def check(good, what):
    global bad
    print("ok  " if good else "FAIL", f"{time.time() - BEGAN:5.1f} s ", what, flush=True)
    bad += not good
def until(what, why, secs=90):
    end = time.time() + secs
    while time.time() < end:
        if r := what(): return check(True, why) or r
        time.sleep(.15)
    check(False, f"{why}, within {secs} s")
    sys.exit(1)
def join(who, port, script):
    open(f"{HOME}/{who}.play", "w").write(script)
    return start(who, "--script", f"{HOME}/{who}.play", "--join", f"127.0.0.1:{port}", "--name", who, "--radius", "5", "--size", "1280,720")
def tell(server, who, words, mark):
    """Says it until they have seen it: a line in the chat fades, and a busy machine may be slow."""
    until(lambda: (ask(server, "say " + words), time.sleep(1.5), mark in log(who) or all(p.poll() is not None for p in running[-1:]))[2], f"{who} hears: {words}")
def spot(server, who):
    until(lambda: who in ask(server, "who"), f"{who} is on {server}")
    time.sleep(1.5)
    d = dict(w.split("=", 1) for w in ask(server, f"as {who} pos").split() if "=" in w)
    return int(d["x"]), int(d["y"]), int(d["z"])


ANN = """
until 60 see everything is ready
until 10 see always trust this gate
expect not blocks = assay_table
tap y
until 60 beyond = ready
wait 1.2
shot hop-1-before
hold w
until 40 see you are in the workshop
free w
until 30 see hands full
expect blocks = assay_table
expect hidden Travel there?
aim {x}.5 {y}.8 {far}.5
until 20 files = assay/table_top#
wait 1
shot hop-2-after
tap 1
wait 0.4
# the outline of the swayrod is there without asking anyone
shot hop-3-rod
aim {tx}.5 {y}.6 {front}
wait 0.3
click right
until 10 see It knows
wait 0.6
shot hop-4-table
tap escape
until 90 see a new lamp stands
wait 1
expect get {x} {top} {far} = noon_lamp
shot hop-5-edited
until 90 see sleeps until it is back
wait 1.5
expect get {tx} {y} {far} = assay_table
shot hop-6-asleep
until 90 see everything awake
wait 2
expect get {tx} {y} {far} = assay_table
shot hop-7-awake
until 60 see go home now
tap escape
wait 0.6
on Return to
click left
until 40 see welcome back
wait 2
expect not blocks = assay_table
expect not blocks = noon_lamp
expect not files = assay/
expect get {hx} {hy} {hz} = bonestone
shot hop-8-home
"""
BEA = """
until 60 see the late one
expect blocks = noon_lamp
expect get {x} {top} {far} = noon_lamp
expect get {tx} {y} {far} = assay_table
aim {x}.5 {y}.8 {far}.5
until 20 files = assay/table_top#
wait 2
shot late
"""


def gates(plugin):
    """Two servers, each with a gate to the other. Where the gates' makers stood."""
    shutil.rmtree(HOME, ignore_errors=True)
    os.makedirs(f"{HOME}/s2/plugins")
    if plugin: shutil.copytree(f"{ROOT}/plugins/assay", f"{HOME}/s2/plugins/assay")
    for d in ("sdk", "docs"): os.symlink(f"{ROOT}/{d}", f"{HOME}/s2/{d}")
    for k in (1, 2): start(f"s{k}", "--server", "--fresh", "--seed", str(40 + k), "--world", f"w{k}", "--bind", "127.0.0.1", "--port", str(P + k - 1))
    until(lambda: ask("s1", "rule").startswith("ok"), "a plain server")
    if plugin:
        until(lambda: "assay v1: running" in ask("s2", "plugins"), "a server with the plugin", 120)
        check("assay" not in ask("s1", "blocks"), "the plain one knows nothing of it")
    else: until(lambda: ask("s2", "rule").startswith("ok"), "another server")
    at = {}
    for k in (2, 1):
        scout = join(f"scout{k}", P + k - 1, "wait 90")
        x, y, z = spot(f"s{k}", f"scout{k}")
        for l in ("time 0.31", f"fill {x - 10} {y} {z - 30} {x + 10} {y + 12} {z + 6} air", f"fill {x - 10} {y - 1} {z - 30} {x + 10} {y - 1} {z + 6} bonestone"):
            r = ask(f"s{k}", l)
            if "error" in r: check(False, f"{l}: {r}")
        r = ask(f"s{k}", f"gate {x} {y} {z - 9} eye server 127.0.0.1:{P + 2 - k} {'The workshop' if k == 1 else 'The plain land'}")
        check(r.startswith("ok"), f"gate {k}: {r}")
        at[k] = x, y, z
        scout.kill()
    return at


def cross(at, script):
    """Ann joins the plain server and walks through its gate."""
    hx, hy, hz = at[1]
    z = at[2][2]
    ann = join("ann", P, script)
    until(lambda: "ann" in ask("s1", "who"), "ann, whose game nobody touched, is on the plain one")
    time.sleep(1.5)
    ask("s1", f"as ann tp {hx + 0.5} {hy + 0.1} {hz - 1.5}")
    until(lambda: (ask("s1", "say everything is ready"), time.sleep(1.5), "see everything is ready" in log("ann") or ann.poll() is not None)[2], "she stands before the gate", 60)
    until(lambda: "ann" in ask("s2", "who") or ann.poll() is not None, "and has walked through")
    # Moved across a gate's opening from close by, she would be asked whether to go back.
    until(lambda: "z=" + str(z + 5) in ask("s2", "as ann pos") or "z=" + str(z + 6) in ask("s2", "as ann pos") or ann.poll() is not None, "and on, clear of the gate", 60)
    return ann


def main():
    at = gates(True)
    x, y, z = at[2]
    far = z - 20
    for l in (f"fill {x - 6} {y - 1} {far - 3} {x + 6} {y - 1} {far + 2} gloam_tile", f"fill {x - 6} {y} {far - 3} {x + 6} {y + 3} {far - 3} gloam_brick", f"fill {x - 2} {y} {far - 3} {x + 2} {y + 3} {far - 3} gloam_glass",
              f"set {x - 6} {y + 4} {far - 3} cinder_lamp", f"set {x + 6} {y + 4} {far - 3} cinder_lamp", f"set {x - 3} {y} {far} assay_table", f"set {x - 2} {y} {far} copper_relay", f"set {x - 1} {y} {far} sunwell",
              f"set {x + 1} {y} {far} bright_sunwell", f"set {x + 2} {y} {far} gloam_relay", f"set {x + 3} {y} {far} mint", f"set {x + 5} {y} {far} zenith_sunwell", f"set {x - 5} {y} {far} cinder_block"):
        r = ask("s2", l)
        if "error" in r: check(False, f"{l}: {r}")
    hx, hy, hz = at[1]
    words = dict(x=x, y=y, top=y + 1, far=far, front=far + 1, tx=x - 3, hx=hx, hy=hy - 1, hz=hz - 14)
    ann = cross(at, ANN.format(**words))
    tell("s2", "ann", "you are in the workshop", "see you are in the workshop")
    ask("s2", f"as ann tp {x + 0.5} {y + 0.1} {far + 3.6}")
    for l in ("as ann give swayrod 1", "as ann give hemite 5"): ask("s2", l)
    ask("s2", "time 0.31")
    tell("s2", "ann", "hands full", "see hands full")
    until(lambda: "hop-2-after" in log("ann") or ann.poll() is not None, "she has seen it")
    until(lambda: "hop-4-table" in log("ann") or ann.poll() is not None, "and used it")
    # Somebody edits the plugin.
    f = f"{HOME}/s2/plugins/assay/goods.blood"
    s = open(f).read()
    open(f, "w").write(s.replace("    defitem assay_salt texture", "    defblock noon_lamp paint=glow base=ffffff accent=ffd060 glow=15\n    defitem assay_salt texture", 1))
    until(lambda: "assay v2: running" in ask("s2", "plugins"), "the edited plugin runs", 120)
    r = ask("s2", f"set {x} {y + 1} {far} noon_lamp")
    check("error" not in r, f"with a block it did not have before: {r}")
    tell("s2", "ann", "a new lamp stands", "see a new lamp stands")
    until(lambda: "hop-5-edited" in log("ann") or ann.poll() is not None, "ann sees it at once")
    os.rename(f"{HOME}/s2/plugins/assay", f"{HOME}/assay")
    until(lambda: "hop-6-asleep" in log("ann") or ann.poll() is not None, "the plugin is gone, its things sleep")
    os.rename(f"{HOME}/assay", f"{HOME}/s2/plugins/assay")
    until(lambda: "assay v" in (r := ask("s2", "plugins")) and "running" in r, "the plugin runs again", 120)
    tell("s2", "ann", "everything awake", "see everything awake")
    until(lambda: "hop-7-awake" in log("ann") or ann.poll() is not None, "it is back, they are awake", 150)
    bea = join("bea", P + 1, BEA.format(**words))
    until(lambda: "bea" in ask("s2", "who"), "bea joins late")
    time.sleep(1)
    ask("s2", f"as bea tp {x + 0.5} {y + 0.1} {far + 6.5}")
    tell("s2", "bea", "the late one", "see the late one")
    check(bea.wait(90) == 0, "and sees the same as ann")
    tell("s2", "ann", "go home now", "see go home now")
    until(lambda: "ann" in ask("s1", "who"), "ann is home")
    tell("s1", "ann", "welcome back", "see welcome back")
    code = ann.wait(90)
    for w in ("ann", "bea"): print("\n".join(l for l in log(w).splitlines() if "FAIL" in l))
    check(code == 0, "and nothing of it came along")


MANY, W, H = 6000, 50, 30
FAR = """
until 60 see everything is ready
until 10 see always trust this gate
expect not blocks = z5999
tap y
until 60 beyond = ready
hold w
until 40 see you are in the workshop
free w
expect blocks = z5999
until 60 see look at this
aim {wx}.5 {wy}.5 {wz}.5
wait 4
shot many-there
until 60 see go home now
tap escape
wait 0.6
on Return to
click left
until 40 see welcome back
wait 2
expect not blocks = z5999
expect get {hx} {hy} {hz} = bonestone
shot many-home
"""


def many():
    at = gates(False)
    x, y, z = at[2]
    def bulk(lines):
        r = subprocess.run([TOOL, "-"], input="\n".join(lines) + "\n", env=env("s2"), capture_output=True, text=True, timeout=120)
        check("error" not in r.stdout + r.stderr, f"{len(lines)} commands")
    def color(i): return "".join(f"{int(c * 255):02x}" for c in colorsys.hsv_to_rgb(i % W / W, 1 - .7 * (i // W % H) / H, 1))
    bulk([f"defblock z{i} base={color(i)}" for i in range(MANY)])
    place = lambda i: f"{x + i % W - W // 2} {y + i // W % H} {z - 45}"
    wall = range(MANY - W * H, MANY)
    bulk([f"fill {x - W // 2} {y} {z - 44} {x + W // 2} {y + H} {z - 20} air", f"fill {x - 3} {y + 11} {z - 21} {x + 3} {y + 11} {z - 16} bonestone"] + [f"set {place(i)} z{i}" for i in wall])
    hx, hy, hz = at[1]
    ann = cross(at, FAR.format(hx=hx, hy=hy - 1, hz=hz - 14, wx=x, wy=y + H // 2, wz=z - 45))
    tell("s2", "ann", "you are in the workshop", "see you are in the workshop")
    ask("s2", f"as ann tp {x + 0.5} {y + 12.1} {z - 18.5} 0 0")
    ask("s2", "time 0.31")
    tell("s2", "ann", "look at this", "see look at this")
    until(lambda: "many-there" in log("ann") or ann.poll() is not None, "she has seen the wall")
    tell("s2", "ann", "go home now", "see go home now")
    until(lambda: "ann" in ask("s1", "who"), "ann is home")
    tell("s1", "ann", "welcome back", "see welcome back")
    code = ann.wait(90)
    print("\n".join(l for l in log("ann").splitlines() if "FAIL" in l))
    check(code == 0, "with thousands of blocks there and none of them here")


try: many() if "many" in sys.argv else main()
finally:
    for p in running[::-1]:
        if p.poll() is None: p.send_signal(signal.SIGINT)
    for p in running:
        try: p.wait(10)
        except subprocess.TimeoutExpired: p.kill()
sys.exit(bad > 0)
