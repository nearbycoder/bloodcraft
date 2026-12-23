#!/usr/bin/env python3
"""Two people in one world, each in their own skin: both see the other's, live, after a change and after coming back.

    tests/play/wearing.py        pictures land in .build/play/wear-*/shots; exits 1 if anything didn't happen
"""
import os, shutil, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../tools"))
from play import Game, ROOT

PORT = 29500 + os.getpid() % 900
bad = []


def check(ok, what):
    print("   ok" if ok else "   ! FAILED", what, flush=True)
    if not ok: bad.append(what)


def until(what, f, secs=40):
    t = time.time(); end = t + secs
    while time.time() < end:
        if f(): return check(True, f"{what}, after {time.time() - t:.1f} s")
        time.sleep(0.1)
    check(False, what)


def dress(home, look):
    os.makedirs(f"{home}/skins", exist_ok=True)
    shutil.copy(f"{ROOT}/skins/{look}.skin", f"{home}/skins/.new"); os.replace(f"{home}/skins/.new", f"{home}/skins/me.skin")


def player(name, look, *args, keep=False):
    home = f"{ROOT}/.build/play/wear-{name}"
    if not keep: shutil.rmtree(home, ignore_errors=True)
    dress(home, look)
    return Game(f"wear-{name}", *args, size="960,720", keep=True)


def tag(g): return g.cmd("skin near").split()[3]


def sees(g, who):
    """Whether `g` draws somebody near in what `who` has on."""
    return lambda: f"wears {tag(who)}" in g.cmd("skin near").split("\n", 1)[-1]


if __name__ == "__main__":
    a = player("host", "mossback", "--port", str(PORT), "--bind", "127.0.0.1", "--creative", "--name", "ada")
    b = None
    try:
        b = player("guest", "ribwarden", "--join", f"127.0.0.1:{PORT}", "--name", "bo")
        until("the host sees the guest's skin", sees(a, b))
        until("the guest sees the host's skin", sees(b, a))
        # Face to face on a cleared floor, the guest four steps away.
        x, y, z = a.pos()
        r = a.cmd("time 0.4", f"fill {x-3} {y} {z-3} {x+3} {y+4} {z+7} air", f"fill {x-3} {y-1} {z-3} {x+3} {y-1} {z+7} oldbone", f"tp {x} {y} {z}", f"as bo tp {x} {y} {z+4}"); check("error" not in r, f"the stage is set {r if 'error' in r else ''}")
        a.do(f"wait 1; aim {x} {y + 1} {z + 4}; wait 0.6"); a.shot("guest"); b.do("wait 0.6"); b.shot("host")
        was = tag(b); dress(b.home, "choirbell"); until("a new skin shows while playing", lambda: tag(b) != was and sees(a, b)()); a.do("wait 0.5"); a.shot("changed")
        a.cmd("skin hide"); until("hidden skins are not shown", lambda: "ordinary look" in a.cmd("skin near")); a.do("wait 0.3"); a.shot("hidden"); a.cmd("skin show")
        b.quit(); b = player("guest", "choirbell", "--join", f"127.0.0.1:{PORT}", "--name", "bo", keep=True)
        until("it is still on after coming back", sees(a, b)); until("and the host's is seen again", sees(b, a))
    finally:
        for g in (b, a):
            if g: check(g.quit() == 0, f"{g.name} ends well")
    print("FAILED" if bad else "PLAYED", "wearing"); sys.exit(1 if bad else 0)
