#!/usr/bin/env python3
"""Someone who has never seen a command, using only what is on the screen: makes a creative world, then one friends can
join with a password; a friend, in a second game, gets the password wrong, then right, and goes home again.

A third part has a friend who lives elsewhere join by invite code, with no network: tools/tailcat-fake stands in.

    python3 tests/play/newcomer.py [alone|together|afar]     without a word, all side by side; pictures land in
    .build/play/newcomer, host-by-hand, friend, inviter and farfriend
"""
import glob, os, shutil, subprocess, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
from play import Game, Lost, ROOT

PORT = str(26000 + os.getpid() % 900)    # not the usual one: other games may be running here


def press(*words):
    """Point at each of these words in turn and click."""
    return [s for w in words for s in (f"until 10 see {w}", f"on {w}", "click", "wait 0.35")]


def fill(at, text):
    """Click a box, empty it, and type."""
    return [f"on {at}", "click", "wait 0.15", "hold ctrl", "tap a", "free ctrl", f"type {text}", "wait 0.15"]


def alone(me):
    """A first world, creative, and back to the menu."""
    me.do("until 10 see New world", "expect clear", "shot 1-first")
    me.do(*press("New world"), "expect see Make it and play", "expect clear", "shot 2-new")
    me.do(*press("Creative"), "expect see changed later", *press("Make it and play"))
    me.do("until 20 pos = mode=creative", "wait 1", "expect clear", "shot 3-creative")
    me.do("tap escape", "wait 0.4", "expect see Back to the world", "expect clear", "shot 4-pause", *press("Save and leave"))
    me.do("until 15 see Continue", *press("Worlds"), "expect see Creative", "expect see Only you can play here", "expect clear", "shot 5-worlds")
    for what in ("worlds/*.png", "maps/*/*"):    # where it was left, and what was explored
        if not glob.glob(f"{me.home}/{what}"):
            me.failures.append(f"leaving kept no {what}")


def together(me, friend):
    """A world for friends, with a password, and a friend who gets it wrong first."""
    me.do(*press("New world"), *fill("#name", "Our place"), *press("Who can play", "Friends on my network"))
    me.do(*fill("Nobody needs one", "red kettle"), *press("Advanced"), *fill("25077", PORT), "expect clear", "shot 1-friends", *press("Make it and play"))
    me.do("until 20 pos = mode=survival", "wait 1", "expect clear", "tap escape", "wait 0.3", *press("Friends"), "expect clear", "shot 2-tell-them", "tap escape", "wait 0.3", "tap escape", "wait 0.3")
    friend.do(*press("Servers"), "expect clear", *press("Add a server"), *fill("192.168.1.20 or an invite code", f"127.0.0.1:{PORT}"), *press("Save and join"))
    friend.do("until 15 see asks for a password", "expect clear", "shot 1-asked", "type blue kettle", "tap enter", "until 15 see That password wasn't right", "shot 2-wrong")
    friend.do("hold ctrl", "tap a", "free ctrl", "type red kettle", "tap enter", "until 20 see friend joined", "wait 1", "expect clear", "shot 3-in")
    friend.do("tap escape", "wait 0.4", "expect hidden Save and leave", *press("Leave"), "until 15 see Servers", "expect clear", "shot 4-home")
    me.do("until 15 see left", "tap escape", "wait 0.3", *press("Save and leave"), "until 15 see Continue", *press("Worlds"), "expect see Our place", "expect see Open to friends who know the password", "expect clear", "shot 3-worlds")


def helper():
    """The stand-in for tailcat, in a folder of its own, and the environment that points at it."""
    tool = f"{ROOT}/.build/play/afar-tool"
    shutil.rmtree(tool, ignore_errors=True)
    os.makedirs(f"{tool}/run", 0o700)
    shutil.copy(f"{ROOT}/tools/tailcat-fake", f"{tool}/tailcat")
    return {"BLOODCRAFT_TAILCAT": f"{tool}/tailcat", "XDG_RUNTIME_DIR": f"{tool}/run"}


def say(text):
    return ["tap t", "wait 0.4", f"type {text}", "tap enter"]


def afar(me, friend):
    """A world made for one is opened by invite code while playing; the friend pastes the code, and the world never stops for them."""
    me.do(*press("New world"), *fill("#name", "Far place"), *press("Make it and play"), "until 25 pos = mode=survival", "wait 1", "tap escape", "wait 0.4")
    me.do(*press("Friends", "Invite code"), "expect clear", "shot 1-closed", *press("Open by invite code"), "until 20 see Copy code", "wait 0.3", "expect clear", "shot 2-code")
    code = next((w for w in me.cmd("far code").split() if w.startswith("tc")), "")
    if not code:
        me.failures.append("no code to give: " + me.cmd("far code"))
        return
    friend.do(*press("Servers", "Add a server"), *fill("192.168.1.20 or an invite code", code), "expect clear", "shot 1-code", *press("Save and join"))
    # The host is still on the page with the code. The world has to go on for the friend all the same.
    friend.do("until 40 see farfriend joined", "wait 3", "expect clear", "shot 2-in", *say("found you"))
    me.do("until 30 see Here by invite", "wait 0.3", "expect clear", "shot 3-friend")
    me.do("tap escape", "wait 0.4", "shot 4-back", "tap escape", "wait 0.4", "tap escape", "wait 0.4", "until 20 see found you", *say("hold on"))
    friend.do("until 30 see hold on", "shot 3-talk")
    me.do("wait 1", "tap escape", "wait 0.4", *press("Friends", "Invite code", "New code"), "until 20 see Copy code", "wait 1", "expect who = farfriend")
    if code in me.cmd("far code"):
        me.failures.append("New code gave the old one")
    me.do(*press("Close"), "until 20 see Open by invite code")
    friend.do("until 40 see The world was closed", "wait 0.5", "expect clear", "shot 4-told")


PARTS = {"alone": (alone, ["newcomer"]), "together": (together, ["host-by-hand", "friend"]), "afar": (afar, ["inviter", "farfriend"])}


def main(part):
    if not part:    # all at once
        jobs = [subprocess.Popen([sys.executable, __file__, p]) for p in PARTS]
        return max(p.wait() for p in jobs)
    if part not in PARTS:
        print("parts:", " ".join(PARTS))
        return 2
    play, names = PARTS[part]
    t, games, env = time.time(), [], helper() if part == "afar" else None
    try:
        for n in names:
            games.append(Game(n, "--menu", "--name", n, fresh=False, env=env))
        play(*games)
    except Lost as e:
        print("LOST", e)
        games and games[0].failures.append("lost a game")
    finally:
        for g in games:
            g.quit()
    bad = [f for g in games for f in g.failures] if games else ["nothing started"]
    for f in bad:
        print("FAIL", f)
    print(f"newcomer {part}: {len(bad)} problems in {time.time() - t:.0f} s")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main((sys.argv + [""])[1]))
