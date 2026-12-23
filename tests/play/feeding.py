#!/usr/bin/env python3
"""Offers the field crops to the animals that like them, in a running game, by hand.

    tests/play/feeding.py [ANIMAL...]     without a name, every pair below

For each: the line on the screen names the crop, clicks with it win the animal over, one more makes it look for a
mate, and every helping comes out of the hand. Two of a kind then have young. Exits with 1 if any of it fails."""
import os, sys, threading, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../tools"))
from play import Game

LIKES = [("tussock", "oxbarley"), ("sallow", "pagecole"), ("dibble", "yardbean"), ("hodder", "juggourd"), ("scarp", "clubmillet"),
         ("rootle", "drumroot"), ("vigil", "watchfruit"), ("madder", "veinchard"), ("madder", "inkbulb"), ("hackle", "raw_haunch"),
         ("muffle", "drumroot"), ("dowse", "candleroot"), ("galloon", "oilseed"), ("wend", "glassgrape"),
         ("sallow", "heartpear"), ("scarp", "glassleaf"), ("hackle", "gourdflesh"), ("rootle", "peepcap"), ("hodder", "slagnut"),
         ("vigil", "belldew"), ("madder", "inkcurrant"), ("muffle", "snugpod"), ("dowse", "peepcap"), ("wend", "belldew"),
         ("galloon", "slagnut"), ("glean", "gourdflesh")]
bad = []


def count(g, item):
    return sum(int(w.split(":")[2]) for w in g.cmd("bag").split()[2:] if w.split(":")[1] == item)


def hold(g, item):
    """Its place on the belt, by the number key."""
    at = [int(w.split(":")[0]) for w in g.cmd("bag").split()[2:] if w.split(":")[1] == item]
    if at:
        g.do(f"tap {at[0] + 1}", "wait 0.3")


def tame(g, kind):
    return any(l.startswith(kind + " ") for l in g.cmd("pets").splitlines())


def spot(g, kind, turn=0):
    """Where to look: the middle of the nearest one in the pen, a little above the ground."""
    at = [l.split()[1:4] for l in g.cmd("mobs").splitlines() if l.split()[0] == kind]
    at = sorted((p for p in ([int(float(v)) for v in p] for p in at) if abs(p[0]) < 5 and abs(p[2]) < 7), key=lambda p: -p[2])
    x, y, z = at[turn % len(at)] if at else (0, 0, 0)
    return f"aim {x + 0.5} {y + 0.45} {z + 0.5}" if at else None


def herd(g, kind):
    return sum(l.startswith(kind + " ") for l in g.cmd("pets").splitlines())


def walk_up(g, kind):
    """To where a hand reaches it, if it has gone off to the far side of its stall."""
    s = spot(g, kind)
    if s:
        x, _, z = (float(v) for v in s.split()[1:])
        px, _, pz = (float(v.split("=")[1]) for v in g.cmd("pos").split()[1:4])
        if (x - px) ** 2 + (z - pz) ** 2 > 9:
            g.cmd(f"tp {max(-3, min(3, x * 0.4)):.1f} 90 {max(-3, min(2, z + 2)):.1f}")


def click(g, kind, turn=0):
    s = spot(g, kind, turn)
    return bool(s) and g.do(s, "wait 0.12", "click right", "wait 0.55")


def check(ok, what):
    print("ok  " if ok else "FAIL", what, flush=True)
    if not ok:
        bad.append(what)


def feed(g, kind, food):
    # Those of the dusk sleep by day, in a corner if they can.
    g.cmd("time 0.49" if kind in ("rootle", "glean") else "time 0.3")
    g.cmd("kill", "fill -4 90 -4 4 94 2 air", f"give {food} 40", "tp 0.5 90 1.5", f"spawn {kind} 0.5 90 -1.8")
    g.do("wait 0.2")
    hold(g, food)
    if kind == "vigil":    # bears nobody who stands and stares: crouch, look away, and let it come
        g.do("hold ctrl", "aim 0.5 90 9", "wait 20", limit=60)
    else:
        g.do("free ctrl", "wait 1.5")
    n0 = count(g, food)
    seen = False
    for _ in range(4):    # it may have stepped aside
        s = spot(g, kind)
        if s and g.do(s, "wait 0.15", f"expect see {food.replace('_', ' ')}"):
            seen = True
            break
        g.failures.pop() if g.failures else None
    check(seen, f"{kind}: the screen says it likes {food}")
    clicks = 0
    while not tame(g, kind) and clicks < 24:
        if kind != "vigil":
            walk_up(g, kind)
        click(g, kind)
        clicks += 1
    n1 = count(g, food)
    check(tame(g, kind) and n1 < n0, f"{kind}: won over with {n0 - n1} {food}")
    if kind == "hodder":    # with its bags on it must still eat, not open them
        g.cmd("give hodder_bags 1")
        hold(g, "hodder_bags")
        click(g, kind)
        check(count(g, "hodder_bags") == 0, "hodder: takes its bags")
        hold(g, food)
    if kind == "madder":
        click(g, kind)    # the first helping may only color it
    before = count(g, food)
    mate = False
    for _ in range(4):
        walk_up(g, kind)
        click(g, kind)
        s = spot(g, kind)
        if s and g.do(s, "wait 0.1", "expect see looking for a mate"):
            mate = True
            break
        g.failures.pop() if g.failures else None
    check(mate and count(g, food) < before or mate and kind == "madder", f"{kind}: eats {food} and looks for a mate")
    g.shot(f"{kind}-{food}")


def young(g, kind, food):
    """A second one, fed the same, and what comes of it."""
    g.cmd(f"spawn {kind} -2.2 90 -0.5", "tame 8")
    for turn in range(40):
        if herd(g, kind) >= 3:
            break
        click(g, kind, turn)
        g.do("wait 0.4")
    check(herd(g, kind) >= 3, f"{kind}: two fed on {food} have young")


def play(n, pairs):
    with Game(f"feeding-{n}", "--radius", "3", size="960,540") as g:
        g.do("wait 1.5")
        # A pen of one stall, so they stay where the hand can reach them.
        g.cmd("time 0.3", "tp 0 90 0", "fill -8 89 -9 8 89 6 veinmoss", "fill -8 90 -9 8 96 6 air", "fill -5 90 -5 5 94 3 bonestone", "fill -4 90 -4 4 94 2 air")
        for kind, food in pairs:
            feed(g, kind, food)
            if kind in ("tussock", "muffle"):
                young(g, kind, food)


want = sys.argv[1:]
todo = [p for p in LIKES if not want or p[0] in want]
lanes = min(3, len(todo))


def lane(i):
    try:
        play(i, todo[i::lanes])
    except Exception as e:    # a game that stopped halfway has checked nothing
        check(False, f"lane {i} broke off: {e!r}")


ts = [threading.Thread(target=lane, args=(i,)) for i in range(lanes)]
for t in ts:
    t.start()
for t in ts:
    t.join()
print(f"{len(bad)} failed")
sys.exit(1 if bad else 0)
