#!/usr/bin/env python3
"""From empty hands to the shard pick, with keys and mouse alone, timing every rung.

    python3 tests/play/ladder.py [SEED]     five to fifteen minutes; prints when each thing was made
"""
import json, os, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
from play import Game

SOFT = {"air", "threadgrass", "glowcap", "petal", "goldpetal"}


class Climb:
    def __init__(self, g):
        self.g, self.t0, self.low = g, time.time(), {"health": 100, "food": 100, "warmth": 100}

    def say(self, what):
        s = self.g.stats()
        t = time.time() - self.t0
        print(f"{int(t // 60)}:{int(t % 60):02d}  {what:34} day {s['day']} {s['time']:>4}  health {s['health']} food {s['food']} warmth {s['warmth']}", flush=True)

    def me(self):
        return json.loads(self.g.cmd("query player")[3:])

    def bag(self):
        out = {}
        for q in self.me()["bag"]:
            out[q["item"]] = out.get(q["item"], 0) + q["count"]
        return out

    def has(self, item):
        return self.bag().get(item, 0)

    def spot(self, i):
        """Picks up or puts down what is in a satchel slot."""
        return f"on #slot {i}; click left; wait 0.15"

    def hold(self, item):
        """Puts it in hand, swapping it into the last quick slot first if it lies deeper."""
        at = [q["slot"] for q in self.me()["bag"] if q["item"] == item]
        if not at:
            return False
        k = min(at)
        if k > 7:
            self.g.do("tap e; wait 0.3", self.spot(k), self.spot(7), self.spot(k), "tap escape; wait 0.2")
            k = 7
        self.g.do(f"tap {k + 1}; wait 0.05")
        return (self.me()["held"] or {}).get("item") == item

    def best(self):
        own = self.bag()
        for t in ("hemite_pick", "copper_pick", "bone_pick", "rib_pick"):
            if t in own and self.hold(t):
                return

    def make(self, item, times=1):
        """Clicks the recipe in the open satchel."""
        self.g.do("tap e; wait 0.25", f"on #recipe {item.replace('_', ' ')}", "click left; wait 0.15", "on Make one", *["click left; wait 0.12"] * times, "tap escape; wait 0.15")

    def get(self, p):
        return self.g.cmd("get %d %d %d" % p).split()[1]

    def clear(self, p):
        if self.get(p) not in SOFT:
            self.g.do("dig %d %d %d 14" % p, limit=20)

    def tunnel(self, to, stop, limit=150):
        """Digs a walkable stair to a block and takes it."""
        end = time.time() + limit
        while time.time() < end and not stop():
            x, y, z = self.g.pos()
            dx, dy, dz = to[0] - x, to[1] - y, to[2] - z
            if abs(dx) + abs(dz) <= 1 and -1 <= dy <= 2:
                break
            along = (1 if dx > 0 else -1, 0) if abs(dx) >= abs(dz) else (0, 1 if dz > 0 else -1)
            step = -1 if dy < 0 else 1 if dy > 1 else 0
            nx, nz = x + along[0], z + along[1]
            if step == 1:
                self.clear((x, y + 2, z))
            for k in ((2, 1, 0) if step == -1 else (1, 0)):
                self.clear((nx, y + k + min(step, 0) + (1 if step == 1 else 0), nz))
            if step == -1 and self.get((nx, y - 2, nz)) in ("air", "ichor") and self.get((nx, y - 3, nz)) in ("air", "ichor"):
                return False  # a drop or a pool ahead
            self.g.do(f"walk {nx + .5} {nz + .5} 3", limit=6)
            if self.g.pos() == (x, y, z):
                self.g.do("hold w; tap space; wait 0.4; free w")
        self.clear(to)
        self.g.do(f"walk {to[0] + .5} {to[2] + .5} 1.5", limit=4)
        return True

    def back_off(self, far=10):
        """Away from a ledge with a drop on every side: level, whichever way the floor holds longest, digging if need be."""
        x, y, z = self.g.pos()
        def floor(d):
            n = 0
            while n < far and self.get((x + d[0] * (n + 1), y - 1, z + d[1] * (n + 1))) not in SOFT | {"ichor"}:
                n += 1
            return n
        n, d = max((floor(d), d) for d in ((1, 0), (0, 1), (-1, 0), (0, -1)))
        if n:
            self.tunnel((x + d[0] * n, y, z + d[1] * n), lambda: False, 60)

    def forge(self, item, *look, first=()):
        """Sets the forge down, makes one thing in it, and packs the forge up again. `first` is what to smelt before: (ingot, how many)."""
        g = self.g
        x, y, z = g.pos()
        self.best()
        self.clear((x + 1, y, z))
        self.clear((x + 1, y + 1, z))
        self.hold("forge")
        g.do(f"walk {x + .3} {z + .5} 1; aim {x + 1.5} {y - .02} {z + .5}; wait 0.1; click right; wait 0.3")
        at = g.near("forge", 3, 3, 3)
        if not at:
            return False
        for what, times in ([first] if first else []) + [(item, 1)]:
            self.best()
            name = what.replace("_", " ")
            g.do("aim %f %f %f; wait 0.1; click right; wait 0.4" % (at[0][0] + .5, at[0][1] + .5, at[0][2] + .5),
                 # Off the slots first: what the pointer rests on is named in a box that covers the list.
                 f"point 0.5 0.95; tap /; type {name[:-1]}; wait 0.2; tap enter; wait 0.1", "on Smelt one", *["click left; wait 0.3"] * times, *look,
                 f"wait {5 + times * 5}", "point 0.5 0.95; wait 0.1; on #forge 4; click left; wait 0.2", self.spot(31), "tap escape; wait 0.2", limit=30 + times * 6)
        self.clear(at[0])
        g.do(f"walk {at[0][0] + .5} {at[0][2] + .5} 1.5", limit=4)
        return self.has(item) > 0

    def fetch(self, block, item, n, r=14, up=6, down=14, limit=240):
        end, bad, turn, stuck = time.time() + limit, set(), 0, 0
        while self.has(item) < n and time.time() < end:
            self.best()
            seen = lambda n: n in (block, "deep_" + block)
            at = [p for p in self.g.near(seen, r, up, down) if p not in bad] or \
                 [p for p in self.g.near(seen, r + 10, up, down + 6) if p not in bad]
            if stuck >= 4:
                self.back_off()
                bad, stuck = set(), 0
                continue
            if not at:
                # Nothing in sight: go deeper and look again, turning where a cave is in the way.
                x, y, z = self.g.pos()
                dx, dz = ((1, 0), (0, 1), (-1, 0), (0, -1))[turn % 4]
                if y < 14:
                    self.tunnel((x + dx * 9, y, z + dz * 9), lambda: False, 40)
                    turn += 1
                elif not self.tunnel((x + dx * 6, y - 6, z + dz * 6), lambda: False, 40):
                    turn, stuck = turn + 1, stuck + 1
                continue
            stuck = 0 if self.tunnel(at[0], lambda: self.has(item) >= n, 60) else stuck + 1
            bad.add(at[0])
        return self.has(item) >= n


def main(seed="7"):
    g = Game(f"ladder{seed}", "--seed", seed)
    c = Climb(g)
    ok = True
    try:
        g.do("wait 1")
        c.say("woke")
        logs = 0
        while c.has("ribwood") < 7 and logs < 24:
            at = g.near("ribwood", 24, 3, 6)
            if not at:
                print("no tree in reach"); return 1
            p = at[0]
            x, _, z = g.pos()
            if abs(p[0] - x) + abs(p[2] - z) > 3:
                g.do(f"walk {p[0] + 1.6} {p[2] + .5} 12", limit=16)
            g.do("dig %d %d %d 6" % p, f"walk {p[0] + .5} {p[2] + .5} 1.2", limit=12)
            logs += 1
        c.say(f"{c.has('ribwood')} ribwood")
        c.make("ribplank", 5); c.make("splinter", 4); c.make("rib_pick")
        c.say("rib pick" if c.has("rib_pick") else "NO rib pick")
        c.fetch("bonestone", "bonestone", 14)
        c.say(f"{c.has('bonestone')} bonestone")
        c.make("bone_pick")
        c.say("bone pick" if c.has("bone_pick") else "NO bone pick")
        c.fetch("coalclot", "coal", 5)
        c.say(f"{c.has('coal')} coal")
        c.fetch("bonestone", "bonestone", 9)
        c.make("forge")
        c.say("forge" if c.has("forge") else "NO forge")
        c.fetch("copper_ore", "raw_copper", 3)
        c.say(f"{c.has('raw_copper')} raw copper")
        c.say("copper pick" if c.forge("copper_pick", first=("copper_ingot", 3)) else "NO copper pick")
        c.fetch("hemite_ore", "hemite", 5)
        c.say(f"{c.has('hemite')} hemite")
        ok = c.forge("hemite_pick", "shot forge")
        c.say("hemite pick" if ok else "NO hemite pick")
        if ok:
            c.fetch("hemite_ore", "hemite", 2)
            c.fetch("sunshard_ore", "sunshard", 3, r=16, down=16, limit=420)  # about one clump a chunk
            c.say(f"{c.has('sunshard')} sunshard")
            ok = c.forge("shard_pick")
            c.say("shard pick" if ok else "NO shard pick")
        print(g.cmd("journal").splitlines()[0])
    finally:
        g.quit()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:2]))
