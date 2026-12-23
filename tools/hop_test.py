#!/usr/bin/env python3
"""Two servers with no window, and one player who walks through a gate from the first to the second,
goes back with Return, and tries a gate to a server that is down. Everything on 127.0.0.1.

    python3 tools/hop_test.py [FIRST_PORT]      exit 1 if a step fails; pictures land in .build/hop/ruth/shots
    python3 tools/hop_test.py walk [PORT]       walks through without stopping: what a person sees and how long it takes when
                                                the far side is ready, when it is slow, and when it won't have them after all
                                                only=over, only=slow and so on run just those of them
    python3 tools/hop_test.py plugins [PORT]    the same between two servers whose plugins use the same names for other things
"""
import hashlib, os, shutil, signal, struct, subprocess, sys, time, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/tools")
from play import patch
CLASHES = "plugins" in sys.argv
WALK = "walk" in sys.argv or CLASHES
HOME, GAME, TOOL = f"{ROOT}/.build/{'clash' if CLASHES else 'stroll' if WALK else 'hop'}", f"{ROOT}/.build/bloodcraft", f"{ROOT}/.build/bcraft"
P = next((int(a) for a in sys.argv[1:] if a.isdigit()), 25651 if CLASHES else 25631 if WALK else 25611)
ONLY = [a[5:] for a in sys.argv[1:] if a.startswith("only=")]
running, lost = [], []


def env(who):
    os.makedirs(f"{HOME}/{who}", exist_ok=True)
    return {**os.environ, "BLOODCRAFT_HOME": f"{HOME}/{who}", "BLOODCRAFT_SOCKET": f"/tmp/bchop-{os.getpid()}-{who}"}


def start(who, *args):
    p = subprocess.Popen([GAME, *args], cwd=ROOT, env=env(who), stdout=open(f"{HOME}/{who}/log", "w"), stderr=subprocess.STDOUT)
    running.append(p)
    return p


def ask(who, line):
    r = subprocess.run([TOOL, *line.split()], env=env(who), capture_output=True, text=True, timeout=60)
    return (r.stdout + r.stderr).strip()


def until(what, secs=90):
    end = time.time() + secs
    while time.time() < end:
        if r := what():
            return r
        time.sleep(0.1)
    sys.exit("hop_test: waited too long; see .build/hop/*/log")


def join(who, port, script):
    open(f"{HOME}/{who}.play", "w").write(script)
    return start(who, "--script", f"{HOME}/{who}.play", "--join", f"127.0.0.1:{port}", "--name", who, "--radius", "4", "--size", "1280,720")


def place(server, who):
    """Where a player stands, once they do."""
    until(lambda: who in ask(server, "who"))
    time.sleep(1.5)
    return spot(server, who)


def log(who):
    return open(f"{HOME}/{who}/log").read()


def spot(server, who):
    d = until(lambda: (d := dict(w.split("=", 1) for w in ask(server, f"as {who} pos").split() if "=" in w)) and "x" in d and d)
    return int(d["x"]), int(d["y"]), int(d["z"])


SCRIPT = """
until 30 see everything is ready
wait 1
shot gate
hold w
until 30 see Travel there?
free w
wait 0.6
expect clear
shot prompt
on Stay
click left
wait 0.5
expect hidden Travel there?
hold s
wait 0.3
free s
wait 1.6
hold w
until 30 see Travel there?
free w
wait 0.6
on Travel
move 0 0
click left
until 40 see Far Shore
until 40 see in the second world
wait 1
expect hidden Travel there?
shot arrived
until 60 see Lost touch
until 60 see Found the world again
until 30 see the line is back
wait 0.5
tap escape
wait 0.6
expect clear
shot pause
on Return to
click left
until 40 see back in the first
wait 1
expect hidden Travel there?
shot returned
until 40 see the far side is down
hold s
wait 0.3
free s
wait 1.6
hold w
until 30 see Travel there?
free w
wait 0.6
on Travel
click left
until 25 see Nobody answered
expect clear
shot down
"""


def serve(k, *more):
    return start(f"s{k}", "--server", "--seed", str(40 + k), "--world", f"w{k}", "--bind", "127.0.0.1", "--port", str(P + k - 1), *more)


def main():
    shutil.rmtree(HOME, ignore_errors=True)
    serve(1, "--fresh")
    second = serve(2, "--fresh", "--creative")
    for k in (1, 2):
        until(lambda: ask(f"s{k}", "rule").startswith("ok"))
        ask(f"s{k}", "time 0.3")
    # Somebody looks at the second world first, so its gate can go where newcomers land.
    scout = join("scout", P + 1, "wait 60")
    ruth = join("ruth", P, SCRIPT)
    x, y, z = place("s2", "scout")
    print("second:", ask("s2", f"gate {x} {y} {z - 6} halo server 127.0.0.1:{P} First Shore"), flush=True)
    scout.kill()
    x, y, z = place("s1", "ruth")
    print("first:", ask("s1", f"gate {x} {y} {z - 9} needle server 127.0.0.1:{P + 1} Far Shore"), flush=True)
    ask("s1", f"as ruth tp {x + 0.5} {y + 0.1} {z - 9 + 2.6}")    # on the paving in front of it
    ask("s1", "say everything is ready")
    until(lambda: "ruth" in ask("s2", "who") or ruth.poll() is not None)
    print("arrived:", ask("s2", "as ruth pos"), flush=True)
    ask("s2", "say in the second world")
    until(lambda: os.path.exists(f"{HOME}/ruth/shots/arrived.png") or ruth.poll() is not None)
    was = spot("s2", "ruth")
    # The line drops after the hop: they must come back to this server and this place, not to the first.
    # A server that says goodbye is not a dropped line, so this one freezes for longer than a client waits.
    second.send_signal(signal.SIGSTOP)
    until(lambda: "see Lost touch" in log("ruth") or ruth.poll() is not None)
    second.send_signal(signal.SIGCONT)
    until(lambda: "see Found" in log("ruth") or ruth.poll() is not None)
    now = spot("s2", "ruth")
    print("back after a drop:", now, flush=True)
    if max(abs(a - b) for a, b in zip(was, now)) > 2:
        print("FAIL: they were at", was)
        lost.append("place")
    ask("s2", "say the line is back")
    until(lambda: "ruth" not in ask("s1", "who") or ruth.poll() is not None)
    until(lambda: "ruth" in ask("s1", "who") or ruth.poll() is not None)
    print("returned:", ask("s1", "as ruth pos"), flush=True)
    ask("s1", "say back in the first")
    time.sleep(1.5)
    second.terminate()
    second.wait(20)
    ask("s1", "say the far side is down")
    code = ruth.wait(60)
    print(open(f"{HOME}/ruth/log").read()[-3000:])
    return 1 if lost else code


# ---- walking through ----

READY = """
until 40 see everything is ready
until 10 see always trust this gate
wait 0.4
expect clear
shot asked
tap y
until 40 beyond = ready
wait 1.2
shot ready
"""
# Every third picture of walking through; then the same again, timed, with no pictures to slow it down.
OVER = READY + """
hold w
film cross 150 3
wait 2.6
free w
expect hidden Travel there?
shot over
"""
TIMED = READY + """
time over
hold w
wait 2.6
free w
time
until 20 see they are here
"""
# Skins, and an hour of its own over there: the light in the ring is that world's, and nobody is anybody else
# for even one frame, neither the walker nor the friend who stands waiting.
PUT_ON = """
wait 3
tap /
wait 0.2
type skin wear {}
tap enter
wait 0.3
tap escape
"""
DRESSED = PUT_ON.format("redcourt") + READY + """
expect hour beyond = 76
time dressed
hold w
wait 2.6
free w
until 20 see they are here
wait 2
expect looks = steady
expect not looks = me:plain
expect not looks = friend:plain
expect looks = friend:
time
shot dressed
"""
AWAY = READY + """
move 1309 0
wait 3
until 5 beyond = ready
wait 24
expect beyond = closed
"""
SLOW = """
until 40 see everything is ready
until 10 see always trust this gate
tap y
time slow
hold w
until 10 covered
wait 0.3
shot smoke
until 40 see they are here
free w
time
shot slow
"""
# The same with less motion asked for: what covers the picture has nothing in it that could rush past.
STILL = PUT_ON.replace("skin wear {}", "prefer still on") + SLOW.replace("slow", "still").replace("smoke", "plain")
REFUSED = READY + """
until 20 see the door is shut
time refused
hold w
until 20 see by invitation
free w
wait 1.5
time
shot refused
"""
SILENT = READY + """
until 20 see it has gone quiet
hold w
until 30 see connection was lost
free w
wait 1.5
shot silent
"""


# Both servers have a plugin called signs, with the same names for different things and one picture alike.
CLASH = READY + """
until 20 files = signs/bricks#{red}+
until 20 files = signs/shared#{same}+
expect files = 4:
expect blocks = only_first
shot first
time clash
hold w
until 30 see they are here
free w
time
until 20 files = signs/bricks#{blue}+
until 20 files = signs/bell#{high}+
expect files = 4:
expect files = signs/shared#{same}+
expect not files = {red}
expect not files = {low}
expect not blocks = only_first
expect blocks = only_second
wait 1
shot second
wait 16
tap escape
wait 0.6
on Return to
time back
click left
until 40 see welcome back
time
until 20 files = signs/bricks#{red}+
expect files = 4:
expect not files = {blue}
expect not blocks = only_second
expect blocks = only_first
"""


def png(r, g, b):
    rows = b"".join(b"\0" + b"".join(bytes((r, g, b, 255) if (x // 4 + y // 4) % 2 else (r // 2, g // 2, b // 2, 255)) for x in range(16)) for y in range(16))
    part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 8, 6, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b"")


def wav(step):
    d = b"".join(struct.pack("<h", 9000 if i // step % 2 else -9000) for i in range(4000))
    return b"RIFF" + struct.pack("<I", 36 + len(d)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 22050, 44100, 2, 16) + b"data" + struct.pack("<I", len(d)) + d


def signs(k, look, bell, extra):
    d = f"{HOME}/s{k}/plugins/signs"
    os.makedirs(f"{d}/textures"), os.makedirs(f"{d}/sounds")
    for n in ("sdk", "docs"):
        os.symlink(f"{ROOT}/{n}", f"{HOME}/s{k}/{n}")
    files = {"textures/bricks.png": look, "textures/shared.png": png(200, 200, 90), "textures/other.png": png(k * 40, 90, 90), "sounds/bell.wav": bell}
    for n, b in files.items():
        open(f"{d}/{n}", "wb").write(b)
    open(f"{d}/main.blood", "w").write(f"""namespace signs
pub fn on_event(e: sdk.Event) needs {{ sdk.Game }} {{
    if e.is("load") {{ sdk.run("defblock sign_wall texture=signs/bricks"); sdk.run("defblock {extra} texture=signs/shared") }}
}}
""")


def short(b):
    return hashlib.sha256(b).hexdigest()[:8]


def stroll():
    """A gate to another server, walked into: ready, looked away from, slow, refusing, and gone silent."""
    shutil.rmtree(HOME, ignore_errors=True)
    red, blue, low, high = png(200, 40, 40), png(40, 60, 200), wav(40), wav(15)
    CLASHES and (signs(1, red, low, "only_first"), signs(2, blue, high, "only_second"))
    serve(1, "--fresh", "--creative")
    second = serve(2, "--fresh", "--creative")
    for k in (1, 2):
        until(lambda: ask(f"s{k}", "rule").startswith("ok"))
        ask(f"s{k}", "time 0.3")
        CLASHES and until(lambda: "sign_wall" in ask(f"s{k}", "blocks"), 200)
    at = {}
    for k, far, name in ((2, P, "First Shore"), (1, P + 1, "Far Shore")):
        scout = join(f"scout{k}", P + k - 1, "wait 90")
        x, y, z = place(f"s{k}", f"scout{k}")
        # Clear ground, so what is measured is the gate and not the hill in front of it.
        ask(f"s{k}", f"fill {x - 6} {y} {z - 16} {x + 6} {y + 9} {z + 4} air")
        ask(f"s{k}", f"fill {x - 6} {y - 1} {z - 16} {x + 6} {y - 1} {z + 4} bonestone")
        print(f"gate {k}:", ask(f"s{k}", f"gate {x} {y} {z - 9} eye server 127.0.0.1:{far} {name}"), flush=True)
        at[k] = x, y, z - 9
        scout.kill()
    x, y, z = at[1]

    def walk(who, script, during, held=False):
        """With `held` the far server stands still from before they set out until `during` lets it go on."""
        if ONLY and who not in ONLY:
            return
        p = join(who, P, script)
        place("s1", who)
        ask("s1", f"as {who} tp {x + 0.5} {y + 0.1} {z + 7.5}")
        if held:
            second.send_signal(signal.SIGSTOP)
        # Said again until they have seen it: a busy machine may still be loading when it fades.
        until(lambda: (ask("s1", "say everything is ready"), time.sleep(1.5), "see everything is ready" in log(who) or p.poll() is not None)[2], 60)
        try:
            during(lambda what: until(lambda: what in log(who) or p.poll() is not None))
            code = p.wait(240)    # fifty pictures take two minutes when other games share the graphics card
        except (Exception, SystemExit) as e:
            code = e
        for l in log(who).splitlines():
            if l.startswith("time: ") or "FAIL" in l or "fail" in l:
                print(f"  {l}", flush=True)
        print(f"{'ok  ' if code == 0 else 'FAIL'} {who}", flush=True)
        if code != 0:
            print(log(who)[-1200:])
            lost.append(who)
        p.kill()
        if held:
            second.send_signal(signal.SIGCONT)

    def ready(wait):
        wait("ok until 40 beyond = ready")
        w = ask("s2", "who")
        if any(n in w for n in ("over", "timed", "away", "refused", "silent", "clash")):
            print("FAIL: a looker is listed:", w)
            lost.append("listed")

    def arrives(who):
        until(lambda: who in ask("s2", "who"))
        d = [abs(a - b) for a, b in zip(spot("s2", who), at[2])]
        if max(d) > 14:
            print("FAIL: they came out far from the gate:", d)
            lost.append("place")
        ask("s2", "say they are here")

    def slow(wait):
        wait("smoke.png")
        time.sleep(3)
        second.send_signal(signal.SIGCONT)
        arrives("slow")

    def still(wait):
        wait("plain.png")
        time.sleep(3)
        second.send_signal(signal.SIGCONT)
        arrives("still")
        # To the left of the words, where the walls of the passage would be.
        light = patch(f"{HOME}/still/shots/plain.png", 120, 240, 320, 480)
        if max(light) - min(light) > 3:
            print(f"FAIL: with reduced motion on, what lies between two worlds isn't plain: light {min(light)} to {max(light)}")
            lost.append("still")

    def refused(wait):
        ready(wait)
        ask("s2", "invite only")
        ask("s1", "say the door is shut")

    def silent(wait):
        ready(wait)
        second.send_signal(signal.SIGSTOP)
        ask("s1", "say it has gone quiet")
        wait("ok until 30 see connection was lost")
        second.send_signal(signal.SIGCONT)

    def leaves(wait):
        ready(wait)
        wait("ok expect beyond = closed")

    if CLASHES:
        kept = lambda: os.stat(f"{HOME}/clash/.build/assets/{hashlib.sha256(png(200, 200, 90)).hexdigest()[:32]}").st_ino

        def clash(wait):
            ready(wait)
            wait("files = signs/shared")
            had = kept()
            arrives("clash")
            wait("second.png")
            until(lambda: "clash" in ask("s1", "who"))
            ask("s1", "say welcome back")
            if kept() != had:
                print("FAIL: the picture both servers have was fetched twice")
                lost.append("twice")

        walk("clash", CLASH.format(red=short(red), blue=short(blue), low=short(low), high=short(high), same=short(png(200, 200, 90))), clash)
        walk("refused", REFUSED + f"expect files = signs/bricks#{short(red)}+\nexpect not files = {short(blue)}\nexpect blocks = only_first\nexpect not blocks = only_second\n", refused)
        return 1 if lost else 0
    walk("over", OVER, ready)
    walk("timed", TIMED, lambda w: (ready(w), arrives("timed")))
    if not ONLY or "dressed" in ONLY:
        ask("s2", "rule day_length 7200")    # so that the hour stays put
        ask("s2", "time 0.758")
        friend = join("friend", P + 1, PUT_ON.format("saltwidow") + "wait 200")
        place("s2", "friend")
        x2, y2, z2 = at[2]
        ask("s2", f"as friend tp {x2 + 2.5} {y2 + 0.1} {z2 + 7.5}")
        walk("dressed", DRESSED, lambda w: (ready(w), arrives("dressed")))
        friend.kill()
        ask("s2", "rule day_length 600")
        ask("s2", "time 0.3")
    walk("away", AWAY, leaves)
    walk("slow", SLOW, slow, held=True)
    walk("still", STILL, still, held=True)
    walk("refused", REFUSED, refused)
    ask("s2", "invite everyone")
    walk("silent", SILENT, silent)
    if any(n in ask("s2", "who") for n in ("refused", "silent", "away")):
        lost.append("someone is left behind")
    return 1 if lost else 0


try:
    sys.exit(stroll() if WALK else main())
finally:
    for p in running:
        p.kill() if p.poll() is None else None
