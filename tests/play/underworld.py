#!/usr/bin/env python3
"""The way to the Morrowless in survival, by hand: makes the parts of a gate at a forge, sets the ring up block by
block, puts the wayheart in, walks through, looks around below, and comes home by the gate that grew there.

    python3 tests/play/underworld.py [SEED]     under a minute; pictures land in .build/play/underworld/shots

Only the raw stuff is given, since digging for it takes longer than a play should. tests/play/ladder.py does dig for its
own hemite, and the test in core/obtain_tests.blood finds a way to everything.
"""
import os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plays import Game, Lost, have, hold, make, note

RAW = {"bonebrick": 12, "hemite": 8, "clotjelly": 3, "sunshard": 2}


def start(g, name, forge):
    """Sets a forge to work, looking the thing up first: there is more to make than one page shows. The last letter
    is left out so that only the row, and not the search field, has the whole name."""
    g.do("aim %s %s %s" % forge, "wait 0.1", "click right", "until 6 see Forge", "wait 0.1", f"tap /; type {name[:-1]}; wait 0.2; tap enter; wait 0.1", f"on {name}", "click; wait 0.3",
         f"shot make-{name.replace(' ', '-')}", "tap escape", "wait 0.2")


def fetch(g, name, forge):
    """Takes what the forge has made into the satchel."""
    g.do("aim %s %s %s" % forge, "wait 0.1", "click right", "until 6 see Forge", "wait 0.1", "point 0.5 0.95; wait 0.1", "on #forge 4; click; wait 0.2", "tap escape", "wait 0.3")
    if not have(g, name.replace(" ", "_")):
        g.failures.append(f"could not make {name}")


def put(g, name, at, against):
    """Places a block in the cell AT by clicking the face of the one at AGAINST that looks at it."""
    hold(g, name)
    aim = [c + .5 + (a - c) * .49 for a, c in zip(at, against)]
    g.do("aim %s %s %s; wait 0.05; click right; wait 0.15" % tuple(aim))
    w = g.scan(6, 7, 4)
    if w.get(at) != name:
        g.failures.append(f"{name} did not go to {at}: {w.get(at)} is there")
        return False
    return True


def level(g, x, y, z):
    """A flat, clear spot to build on: a way to a gate over a bush is another play's worry."""
    g.cmd(f"fill {x - 3} {y - 2} {z - 4} {x + 3} {y - 1} {z + 4} bonestone", f"fill {x - 3} {y} {z - 4} {x + 3} {y + 6} {z + 4} air")


def through(g, where):
    """Walks ahead until the world on the other side is there. Returns whether it came."""
    was = g.pos()
    g.do("hold w")
    end = time.time() + 12
    while time.time() < end and abs(g.pos()[0] - was[0]) < 5000:
        time.sleep(.1)
    g.do("free w")
    if abs(g.pos()[0] - was[0]) < 5000:
        g.failures.append(f"walking into the gate did not lead {where}: {g.pos()}")
        return False
    return True


def underworld(*options):
    with Game("underworld", *options) as g:
        g.do("wait 1", "expect clear")
        x, y, z = (int(c // 1) for c in g.pos())
        level(g, x, y, z)
        g.cmd("time 0.35", f"tp {x} {y} {z + 2}", f"set {x + 2} {y} {z + 2} forge", f"set {x - 2} {y} {z + 2} forge", *[f"give {n} {k}" for n, k in RAW.items()])
        g.do("wait 0.6")
        make(g, "gaterib", 3)
        socket, heart = ((x + d, y + .5, z + 2.5) for d in (2.02, -.98))
        start(g, "gate socket", socket)
        start(g, "wayheart", heart)
        g.do("wait 7")
        fetch(g, "gate socket", socket)
        fetch(g, "wayheart", heart)
        note(g, "made")
        # The lowest rib goes in the ground, the sides stand on it, and the socket hangs off one more rib.
        g.cmd(f"tp {x} {y} {z + 1}")    # over the hole, to see its floor
        g.do("wait 0.3", f"dig {x} {y - 1} {z} 12")
        put(g, "gaterib", (x, y - 1, z), (x, y - 2, z))
        # Two blocks to stand on, or the tops of the sides are out of sight.
        g.cmd(f"fill {x} {y} {z + 2} {x} {y + 1} {z + 2} bonestone", f"tp {x} {y + 2} {z + 2}")
        g.do("wait 0.3")
        for side in (-1, 1):
            for up in range(3):
                put(g, "gaterib", (x + side, y + up, z), (x + side, y + up - 1, z))
        put(g, "gaterib", (x - 1, y + 3, z), (x - 1, y + 2, z))
        put(g, "gate_socket", (x, y + 3, z), (x - 1, y + 3, z))
        g.do("shot ring", "expect clear")
        hold(g, "wayheart")
        g.do(f"aim {x + .5} {y + 3.4} {z + 1.0}; click right; wait 0.8", "shot lit", "expect clear")
        note(g, "lit")
        g.cmd(f"fill {x} {y} {z + 2} {x} {y + 1} {z + 2} air", f"tp {x} {y} {z + 2}")
        g.do(f"aim {x + .5} {y + 1.6} {z}", "wait 1", "shot veil")
        g.do("until 20 beyond = ready")
        if through(g, "below"):
            g.do("wait 1", "expect clear")
            note(g, "below")
            if "gaterib" not in g.scan(6, 6, 4).values():
                g.failures.append("no gate to go home by")
            for k in range(3):
                g.do("move 628 0", "wait 0.4", f"shot below{k + 1}")
            # Back the way we came.
            at = g.near("gate_heart", 6, 6, 5)
            if at:
                a, _, c = at[0]
                g.do(f"aim {a + .5} {g.pos()[1] + 1.6} {c + .5}", "wait 0.3", "until 20 beyond = ready", "shot home")
                if through(g, "home"):
                    g.do("wait 0.6", "shot back", "expect clear")
                    note(g, "back")
        return g


if __name__ == "__main__":
    t = time.time()
    try:
        g = underworld(*(["--seed", sys.argv[1]] if len(sys.argv) > 1 else []))
        bad = g.failures
    except Lost as e:
        bad = [str(e)]
    print(f"{time.time() - t:.0f} s,", f"{len(bad)} problems", *bad, sep="\n   ")
    sys.exit(bool(bad))
