"""Longer plays that look at the world and decide. Run one with `tools/play.py NAME`, or several at once:
`tools/play.py survival building visit`. Each ends with a list of what went wrong."""
import math, os, subprocess, sys, threading, time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../tools"))
from play import Game, Lost, ROOT

SOFT = {"loam", "veinmoss", "ashsand", "frostloam"}


def bag(g):
    """{name: (slot, count)}"""
    out = {}
    for w in g.cmd("bag").split()[2:]:
        i, name, n = w.split(":")
        out[name] = (int(i), int(n) + (out[name][1] if name in out else 0))
    return out


def have(g, name):
    return bag(g).get(name, (0, 0))[1]


def solid(name):
    return name != "air" and name not in ("ichor", "water") and not any(w in name for w in ("grass", "cap", "frond", "bloom", "reed", "sprig"))


def collect(g, name, n, r=18, up=7, down=5, secs=60):
    """Walks to the nearest blocks called NAME and digs them until N are carried."""
    end, tried = time.time() + secs, set()
    drop = {"coalclot": "coal", "veinmoss": "loam"}.get(name, name)
    while have(g, drop) < n and time.time() < end:
        w = g.scan(r, up, down)
        x, y, z = g.pos()
        spots = [p for p in g.near(name, world=w) if p not in tried and p[1] <= y + 4]
        if not spots:
            return False
        p = spots[0]
        if math.dist(p, (x, y + 1, z)) > 4.0:
            if not g.do(f"walk {p[0] + .5} {p[2] + .5} 7") and math.dist(g.pos(), p) > 5:
                tried.add(p)
                continue
        if g.do(f"dig {p[0]} {p[1]} {p[2]} 6"):
            g.do(f"walk {p[0] + .5} {p[2] + .5} 1.2; wait 0.7")
        else:
            tried.add(p)
    return have(g, drop) >= n


def make(g, name, times=1):
    """Makes something in the satchel: its picture on the wall first, then the button."""
    before = have(g, name.replace(" ", "_"))
    g.do("tap e", "wait 0.25", f"on #recipe {name}", "click; wait 0.15", "on Make one", *["click; wait 0.12"] * times, "tap e", "wait 0.25")
    got = have(g, name.replace(" ", "_")) > before
    print("   made" if got else "   ! could not make", name, flush=True)
    if not got:
        g.failures.append(f"could not make {name}")
    return got


def hold(g, name):
    """Puts something in the hand with the number keys, moving it to the belt first if needed."""
    b = bag(g)
    if name not in b:
        return False
    i = b[name][0]
    if i > 7:
        g.do("tap e", "wait 0.2", f"on #slot {i}", "click; wait 0.15", "on #slot 7", "click; wait 0.15", f"on #slot {i}", "click; wait 0.15", "tap e", "wait 0.2")
        i = bag(g)[name][0]
    return g.do(f"tap {i + 1}", "wait 0.1")


def put_down(g, name):
    """Places what NAME is on whatever is near, trying spots as a person would. Returns where it went."""
    hold(g, name)
    x, y, z = g.pos()
    for dx, dy, dz in ((0, -.02, -1), (0, -.02, 1), (1, -.02, 0), (-1, -.02, 0), (0, .5, -1.4), (0, .5, 1.4), (1.4, .5, 0), (-1.4, .5, 0), (0, 1.5, -1.4), (0, 1.5, 1.4), (1.4, 1.5, 0), (-1.4, 1.5, 0)):
        had = have(g, name)
        g.do(f"aim {x + .5 + dx} {y + dy} {z + .5 + dz}; click right; wait 0.3")
        if have(g, name) < had:
            return [p for p, n in g.scan(5, 4, 4).items() if n == name]
    return []


def note(g, what):
    s = g.stats()
    print(f"  {what}: day {s['day']} {s['time']}  health {s['health']} food {s['food']} warmth {s['warmth']}  {g.cmd('bag').strip()[3:160]}", flush=True)


def stair(g, need, steps=12):
    """Digs down eastward, two high, so there is a way back up. Returns the way up."""
    x, y, z = g.pos()
    way = [(x, z)]
    for k in range(1, steps):
        if have(g, "bonestone") >= need:
            break
        ok = all([g.do(f"dig {x + k} {y - k + 1 + h} {z} 8") for h in (1, 0, -1)])
        if not ok or not g.do(f"walk {x + k + .5} {z + .5} 3; wait 0.4"):
            break
        way.append((x + k, z))
    return way[::-1]


def survival():
    """The first morning, from an empty satchel: wood, tools and stone."""
    with Game("survival") as g:
        g.do("wait 1", "expect clear", "shot day1")
        note(g, "start")
        if not collect(g, "ribwood", 5, r=24, secs=50):
            g.failures.append(f"only {have(g, 'ribwood')} of 5 ribwood in 50 s")
        note(g, "wood")
        make(g, "ribplank", 4)
        make(g, "splinter", 2)
        make(g, "rib pick")
        make(g, "rib blade")
        hold(g, "rib_pick")
        stair(g, 6)
        note(g, "stone")
        g.shot("pit")
        make(g, "bone pick")
        make(g, "bone blade")
        return g


def camp():
    """The first evening: coal from a seam, a lamp made of it, and light before dark."""
    with Game("camp") as g:
        g.cmd("rule day_length 150", "give bone_pick", "give splinter 4", "time 0.4")
        g.do("wait 1")
        x, y, z = g.pos()
        g.cmd(f"fill {x + 3} {y} {z - 1} {x + 3} {y + 1} {z + 1} coalclot")
        hold(g, "bone_pick")
        if not collect(g, "coalclot", 3, r=9, up=6, down=4, secs=20):
            g.failures.append("could not dig coal")
        make(g, "emberlamp")
        g.cmd("time 0.55")
        lamps = put_down(g, "emberlamp")
        print("   lamps placed:", lamps, flush=True)
        if not lamps:
            g.failures.append("a lamp would not go down")
        g.do("move 0 -250; wait 6", "expect clear")
        g.shot("night")
        note(g, "night")
        return g


def hut(g):
    """A ring of bricks two high with a lamp inside, laid by hand."""
    x, y, z = g.pos()
    hold(g, "bonebrick")
    for h in (0, 1):
        for i, k in ((2, 0), (2, 1), (2, -1), (-2, 0), (-2, 1), (-2, -1), (0, 2), (1, 2), (-1, 2), (0, -2), (1, -2), (-1, -2)):
            g.do(f"aim {x + i + .5} {y + h + .02} {z + k + .5}; click right; wait 0.12")
    bricks = sum(n == "bonebrick" for n in g.scan(4, 3, 3).values())
    print("   bricks placed:", bricks, flush=True)
    if bricks < 12:
        g.failures.append(f"only {bricks} bricks went down")
    hold(g, "emberlamp")
    g.do(f"aim {x + 1.5} {y} {z + 1.5}; click right; wait 0.3")


def days():
    """Three days with a first day's gear: a hut, and what the nights bring. Most hours are skipped, so hunger is not tried here."""
    with Game("days") as g:
        g.cmd("rule day_length 60", "give bone_pick", "give emberlamp 6", "give bonebrick 60", "time 0.1")
        g.do("wait 1")
        x, y, z = g.pos()
        hut(g)
        for day in (1, 2, 3):
            g.cmd("time 0.7")
            g.do("wait 4", "expect clear")
            g.shot(f"night{day}")
            note(g, f"night {day}")
            g.cmd("time 0.97")
            g.do(f"until 10 pos = day={day}")
        hold(g, "bone_pick")
        g.do(f"dig {x + 2} {y + 1} {z} 5; dig {x + 2} {y} {z} 5; walk {x + 5.5} {z + .5} 6")
        note(g, "third morning")
        g.shot("day3")
        return g


def food():
    """A hungry morning: chase something down, and eat it."""
    with Game("food") as g:
        g.cmd("give bone_blade", "time 0.1")
        g.do("wait 1")
        x, y, z = g.pos()
        # A walled yard with one animal in it: wild ones run far, and this is about the chase and the meal.
        g.cmd(f"fill {x - 9} {y - 1} {z - 9} {x + 9} {y + 3} {z + 9} bonebrick", f"fill {x - 8} {y} {z - 8} {x + 8} {y + 8} {z + 8} air", f"spawn loper {x + 6} {y} {z}")
        hold(g, "bone_blade")
        if not hunt(g, 35):
            g.failures.append("caught nothing to eat")
        g.shot("hunt")
        note(g, "hunted")
        return g


def chase(g, at):
    """One moment of a chase: closer, or a blow when near enough."""
    a, b, c = at
    d = math.dist(at, g.pos())
    if d > 3:
        missed = len(g.failures)
        g.do(f"walk {a + .5} {c + .5} {min(1.5, d / 6 + .3):.1f}")
        del g.failures[missed:]    # Falling short of a running animal is not a fault.
    else:
        g.do(f"aim {a + .5} {b + .6} {c + .5}; click; wait 0.25")


def hunt(g, secs=45):
    """Sprints after the nearest creature, sticks with it, and strikes it."""
    end, last = time.time() + secs, None
    g.do("hold shift")
    while time.time() < end:
        x, y, z = g.pos()
        # Follow the one nearest to where the last one was, so the chase does not change its mind.
        by = last or (x, y, z)
        m = [l.split() for l in g.cmd("mobs").splitlines()[1:]]
        m = sorted((math.dist((int(a), int(b), int(c)), by), n, int(a), int(b), int(c)) for n, a, b, c, *_ in m)
        if not m:
            time.sleep(1)
            continue
        if last and m[0][0] > 4:
            # It is down: walk over what it dropped.
            missed = len(g.failures)
            g.do(f"walk {last[0] + .5} {last[2] + .5} 2; wait 0.6")
            del g.failures[missed:]
            n, last = "what was struck", None
            if not any("haunch" in k for k in bag(g)):
                continue
        else:
            n, a, b, c = m[0][1:]
            last = (a, b, c)
            chase(g, last)
        meal = next((k for k in bag(g) if "haunch" in k), None)
        if meal:
            print("   food from", n, flush=True)
            g.do("free shift")
            was = float(g.stats()["food"])
            hold(g, meal)
            g.do("click right; wait 0.4")
            print("   ate it: food", was, "to", g.stats()["food"], flush=True)
            return True
    g.do("free shift")
    print("   caught nothing", flush=True)
    return False


def building():
    """Creative: pick blocks from the list, fly, build and take down."""
    with Game("building", "--creative") as g:
        g.cmd("time 0.2")
        g.do("wait 1", "tap e", "wait 0.3")
        # Take the first block of the list and put it on the belt.
        g.do("on everything; move 0 0; wait 0.1", "shot list", "tap e", "wait 0.3")
        g.cmd("give ribplank 99", "give emberlamp 20", "give clearglass 40")
        x, y, z = g.pos()
        g.cmd(f"fill {x - 6} {y} {z - 6} {x + 6} {y + 7} {z + 6} air", f"fill {x - 6} {y - 1} {z - 6} {x + 6} {y - 1} {z + 6} bonebrick")
        g.do("tap space; wait 0.05; hold space; wait 0.12; free space; wait 0.3; expect fly = yes")
        # From a height of one, always: a little more, and the outer planks are beyond an arm's reach.
        g.cmd(f"tp {x} {y + 1} {z}")
        g.do("wait 0.2", "expect fly = yes")
        hold(g, "ribplank")
        for i in range(-2, 3):
            g.do(f"aim {x + i + .5} {y + .01} {z + 3.5}; click right; wait 0.15")
        ok = sum(n == "ribplank" for n in g.scan(8, 4, 8).values())
        print("   planks placed:", ok, flush=True)
        if ok < 5:
            g.failures.append(f"placed {ok} of 5 planks")
        g.do(f"aim {x + .5} {y + .5} {z + 3.5}", "wait 0.2")
        g.shot("wall")
        g.do(f"dig {x + 1} {y} {z + 3} 2")
        g.do("tap space; wait 0.05; tap space; wait 1.5", "expect pos = mode=creative")
        g.shot("landed")
        return g


def guest(port, name, steps, options=()):
    """Starts a second hidden game that joins and plays STEPS. Returns the process and the path of its log."""
    home = f"{ROOT}/.build/play/{name}"
    os.makedirs(home, exist_ok=True)
    open(f"{home}/guest.play", "w").write("\n".join(steps))
    return subprocess.Popen([f"{ROOT}/.build/bloodcraft", "--join", f"127.0.0.1:{port}", "--name", name, "--script", f"{home}/guest.play", "--size", "1280,720", *options],
                            env={**os.environ, "BLOODCRAFT_HOME": home, "BLOODCRAFT_SOCKET": f"/tmp/bcqa-{os.getpid()}-g.sock"}, stdout=open(f"{home}/log", "w"), stderr=subprocess.STDOUT), f"{home}/log"


def visit():
    """A guest joins a hosted world, both see each other, chat and changes cross over."""
    port = str(25100 + os.getpid() % 400)
    with Game("host", "--port", port, "--name", "hester") as h:
        h.cmd("time 0.2")
        x, y, z = h.pos()
        h.cmd(f"fill {x - 8} {y} {z - 8} {x + 8} {y + 7} {z + 8} air", f"fill {x - 8} {y - 1} {z - 8} {x + 8} {y - 1} {z + 8} veinmoss")
        p, log = guest(port, "gil", [
            "wait 3", "expect pos = mode=survival", "expect clear", "tap t", "wait 0.4", "type good morning", "tap enter",
            "until 20 see good morning", "until 40 see welcome", f"aim {x + .5} {y + 1.2} {z + .5}", "wait 0.3", "shot guest",
            f"until 40 get {x} {y + 6} {z} = bonebrick", "hold w", "wait 1", "free w", "tap e", "wait 0.4", "expect clear", "shot guestbag", "tap e", "wait 4"])
        try:
            h.do("until 40 who = gil", "until 40 see good morning", "tap t", "wait 0.4", "type welcome", "tap enter")
            h.cmd(f"set {x} {y + 6} {z} bonebrick")
            at = [w for w in h.cmd("as gil pos").split() if w[:2] in ("x=", "y=", "z=")]
            if len(at) == 3:
                gx, gy, gz = (int(w[2:]) for w in at)
                h.do(f"aim {gx + .5} {gy + 1.2} {gz + .5}", "wait 0.3")
            h.do("expect clear")
            h.shot("host")
            code = p.wait(120)
        finally:
            if p.poll() is None:
                p.kill()
        print("  " + open(log).read().replace("\n", "\n  "), flush=True)
        if code:
            h.failures.append(f"the guest's script ended with {code}")
        h.do("until 10 see gil left")
        return h


def fixed():
    """A world keeps the mode it was made with: against the console, an operator who visits, and reloading either way."""
    bad, games = [], []

    def one(made, other):
        port = str(25600 + os.getpid() % 300 + 300 * (made == "creative"))
        flag = ["--creative"] if made == "creative" else []
        again = [] if flag else ["--creative"]
        where = f"fixed-{made}"

        def same(g, when):
            now = g.stats()["mode"]
            print(f"   {made}, {when}: {now}", flush=True)
            if now != made:
                bad.append(f"a {made} world became {now} {when}")

        with Game(where, "--port", port, "--name", "hester", *flag) as h:
            same(h, "new")
            for line in (f"mode {other}", f"rule mode {other}", f"rule creative {'on' if made == 'survival' else 'off'}", f"as hester mode {other}"):
                h.cmd(line)
                same(h, f"after `{line}`")
            h.do("tap t", "wait 0.4", f"type /mode {other}", "tap enter", "wait 0.3", "tap /", "wait 0.4", f"type mode {other}", "tap enter", "wait 0.3", "tap escape", "wait 0.2")
            same(h, "after typing it")
            h.do("tap g", "tap f4", "wait 0.3", "tap escape", "wait 0.2")
            same(h, "after the keys other games use")
            p, log = guest(port, f"gil_{made}", ["wait 2", f"expect pos = mode={made}", "tap /", "wait 0.4", f"type mode {other}", "tap enter", "wait 0.5", "tap escape",
                                         "wait 0.2", "shot asked", f"expect pos = mode={made}", "until 40 see operator", "tap /", "wait 0.4", f"type mode {other}", "tap enter", "wait 0.5",
                                         "tap escape", "wait 0.2", f"expect pos = mode={made}"], again)
            h.do(f"until 40 who = gil_{made}", "wait 3")
            h.cmd(f"op gil_{made}")
            if p.wait(120):
                bad.append(f"the guest in the {made} world: " + open(log).read()[-400:])
            same(h, "after the visit")
            h.cmd("save")
        with Game(where, *again, fresh=False, keep=True) as g:
            same(g, f"opened again with {again or 'no flag'}")
        games.append(g)

    # Both kinds of world at once.
    both = [threading.Thread(target=one, args=w) for w in (("survival", "creative"), ("creative", "survival"))]
    for t in both:
        t.start()
    for t in both:
        t.join()
    if len(games) < 2:
        bad.append("a game was lost")
    games[0].failures += bad + [f for g in games[1:] for f in g.failures]
    return games[0]


PLAYS = {"fixed": fixed, "survival": survival, "camp": camp, "days": days, "food": food, "building": building, "visit": visit}


def main(names):
    if len(names) > 1:
        # Side by side: each has its own folder, socket and port.
        jobs = [(n, subprocess.Popen([sys.executable, f"{ROOT}/tools/play.py", n], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)) for n in names]
        bad = 0
        for n, j in jobs:
            print(f"== {n}\n{j.communicate()[0]}", flush=True)
            bad += j.returncode != 0
        return bad
    if names[0] not in PLAYS:
        print("plays:", " ".join(PLAYS))
        return 2
    t = time.time()
    try:
        g = PLAYS[names[0]]()
    except Lost as e:
        print("LOST", e)
        return 1
    for f in g.failures:
        print("FAIL", f)
    print(f"{names[0]}: {len(g.failures)} problems in {time.time() - t:.0f} s")
    return 1 if g.failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or [""]))
