#!/usr/bin/env python3
"""What a world opened from the menu keeps: makes one, digs, walks, marks a place, does a goal, leaves; comes back in the
same game, then quits, starts the game anew and comes back again. Everything of the player's has to be there both times.

    python3 tests/play/keeps.py     under a minute; pictures land in .build/play/keeps/shots
"""
import glob, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from newcomer import fill, press
from play import Game, Lost, patch


def told(g):
    """What the player has: belongings, where, what the map knows, marked places, goals reached."""
    bag = g.cmd("bag").strip().split(" ", 2)[-1]
    disk = re.search(r"(\d+) tiles held, (\d+) on disk", g.cmd("map stats"))
    return {"bag": bag, "at": tuple(round(c) for c in g.pos()), "map": int(disk[2]), "ways": g.cmd("waypoint").strip(),
            "journal": g.cmd("journal").strip()}


def same(g, before, when, mapped=True):
    now = told(g)
    for k in ("bag", "at", "ways", "journal"):
        if now[k] != before[k]:
            g.failures.append(f"{when}, {k} was {before[k][:200]!r} and is {now[k][:200]!r}")
    if mapped and not now["map"]:
        g.failures.append(f"{when}, the map has forgotten everything")


def place(g, shot, when):
    """The title has to show a picture of a place, not plain sky: sky has no detail to its right side."""
    if not glob.glob(f"{g.home}/worlds/*.png"):
        g.failures.append(f"{when}, there is no picture of where the world was left")
    row = patch(f"{g.home}/shots/{shot}.png", 700, 500, 1260, 501)
    if sum(abs(a - b) for a, b in zip(row, row[1:])) < 200:
        g.failures.append(f"{when}, the title shows plain sky")


def play():
    g = Game("keeps", "--menu", "--name", "keeper", fresh=False)
    g.do(*press("New world"), *fill("#name", "Kept"), *fill("#seed", "1865094828"), *press("Make it and play"), "until 25 pos = mode=survival", "wait 1")
    x, y, z = g.pos()
    g.do(f"walk {x + 9} {z} 6", "wait 0.3")
    x, y, z = (int(c // 1) for c in g.pos())
    g.do(f"dig {x} {y - 1} {z} 6", "wait 1.2", "run give coal 3", "run journal done wood", "tap b", "wait 0.6", "run waypoint add kept_here", "wait 0.4", "expect clear", "shot 1-before")
    before = told(g)
    print("  before:", {k: str(v)[:80] for k, v in before.items()}, flush=True)
    g.do("tap escape", "wait 0.5", *press("Save and leave"), "until 15 see Continue", "wait 0.6", "shot 2-title")
    place(g, "2-title", "after leaving")
    g.do(*press("Continue"), "until 25 pos = mode=survival", "wait 1", "shot 3-back")
    same(g, before, "after leaving and coming back")
    for f in glob.glob(f"{g.home}/worlds/*.png"):    # quitting has to keep a picture too
        os.remove(f)
    g.do("tap escape", "wait 0.5", "on Save and quit")
    g.cmd("drive click")
    try:
        g.p.wait(20)
    except Exception:
        g.failures.append("Save and quit did not quit")
    bad = g.failures
    g.quit()
    g = Game("keeps", "--menu", "--name", "keeper", fresh=False, keep=True)
    g.failures += bad
    g.do("until 15 see Continue", "wait 0.6", "shot 4-title")
    place(g, "4-title", "after quitting")
    g.do(*press("Continue"), "until 25 pos = mode=survival", "wait 1", "shot 5-back", "tap m", "wait 0.6", "expect clear", "shot 6-map")
    same(g, before, "after quitting and starting again")
    bad = g.failures
    g.quit()
    # The same world as a browser would have saved it, put into the folder by hand: found, and called what its file is.
    [file] = glob.glob(f"{g.home}/worlds/*.blood-world")
    for f in glob.glob(f"{g.home}/worlds/*"):
        os.rename(f, f"{g.home}/worlds/Far Away (1).blood-world") if f == file else os.remove(f)
    g = Game("keeps", "--menu", "--name", "keeper", fresh=False, keep=True)
    g.failures += bad
    g.do("until 15 see Continue", "expect see Far Away", *press("Continue"), "until 25 pos = mode=survival", "wait 1")
    same(g, before, "after its file came back under another name", mapped=False)    # what the map showed is not in the file
    if not os.path.exists(f"{g.home}/worlds/far_away.blood-world"):
        g.failures.append(f"the file has no plain name: {os.listdir(f'{g.home}/worlds')}")
    g.quit()
    return g.failures


if __name__ == "__main__":
    t = time.time()
    try:
        bad = play()
    except Lost as e:
        bad = [str(e)]
    for f in bad:
        print("FAIL", f)
    print(f"keeps: {len(bad)} problems in {time.time() - t:.0f} s")
    sys.exit(bool(bad))
