#!/usr/bin/env python3
"""Plays plugins/assay on a server of its own: someone with an untouched game joins and uses everything.

    python3 tools/assay_test.py [PORT] [table|works|away|look|land|mint|worth|FILE.play]    exit 1 if a step fails; pictures land in .build/assay25741/ann/shots
"""
import os, shutil, signal, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 25741
HOME, GAME, TOOL = f"{ROOT}/.build/assay{PORT}", f"{ROOT}/.build/bloodcraft", f"{ROOT}/.build/bcraft"
running, BEGAN, bad = [], time.time(), 0


def env(who): return {**os.environ, "BLOODCRAFT_HOME": f"{HOME}/{who}", "BLOODCRAFT_SOCKET": f"/tmp/bcassay-{os.getpid()}-{who}"}
def start(who, *args):
    p = subprocess.Popen([GAME, *args], cwd=ROOT, env=env(who), stdout=open(f"{HOME}/{who}/log", "a"), stderr=subprocess.STDOUT)
    running.append(p)
    return p
def ask(who, line):
    try: r = subprocess.run([TOOL, "-"], input=line + "\n", env=env(who), capture_output=True, text=True, timeout=8)
    except subprocess.TimeoutExpired: return "error: no answer in 8 s"
    return (r.stdout + r.stderr).strip()
def check(good, what, stop=False):
    global bad
    print("ok  " if good else "FAIL", f"{time.time() - BEGAN:5.1f} s ", what, flush=True)
    bad += not good
    if stop and not good: sys.exit(1)
def until(what, why, secs=40):
    end = time.time() + secs
    while time.time() < end:
        if r := what(): return check(True, why) or r
        time.sleep(.15)
    check(False, f"{why}, within {secs} s")


# What the server does before each part, and what ann then does.
TABLE = ("""fill -12 100 -12 12 100 12 bonebrick
    fill -12 101 -12 12 106 12 air
    fill 1 101 -4 6 104 -4 bonestone
    as ann tp 0.5 101 0.5
    set 0 101 -3 assay_table
    as ann give coal 40
    as ann give hemite 12
    as ann give petal 30
    as ann give swayrod 1
    as ann give blue_phial 1""", """
until 90 see ready
wait 1
# feed it: coal, hemite, petals, and one swayrod stays in hand
tap 8
aim 0.5 101.6 -2.5
click right
until 10 see Your satchel
wait 0.5
expect see It knows nothing yet
on #feed.0
click left
until 8 see 4 416 grains
on #feed.1
wait 0.2
click left
until 8 see 9 216 grains
on #feed.2
wait 0.5
shot table-fed
click left
until 8 see 9 276 grains
wait 0.5
shot table-known
# take one hemite back out (it costs what it can be made into)
on #take.hemite
wait 0.6
shot table-tip
on Search what it knows
click left
wait 0.2
type hem
tap enter
wait 1
shot table-search
on #take.hemite
click left
wait 1
shot table-took
tap escape
wait 0.5
expect hidden Your satchel
# a phial
tap 5
aim 0.5 101.6 -2.5
click right
wait 1.5
shot phial
# the rod
tap 4
aim 3.5 101.9 -3.5
wait 0.4
tap g
wait 1
shot sway-before
click right
wait 1
shot sway-after
tap h
wait 1
shot sway-wall
click right
wait 1
shot sway-wall-after
""")

WORKS = ("""fill -12 100 -12 12 100 12 bonebrick
    fill -12 101 -12 12 106 12 air
    fill 5 100 -12 12 100 -5 loam
    time 0.25
    as ann tp 0.5 101 0.5
    as ann give assay_table 1
    as ann give copper_relay 1
    as ann give zenith_sunwell 1
    as ann give mint 1
    as ann give hemite 1
    as ann give violet_phial 1
    as ann give loft_charm 1
    as ann give burst_rod 1
    assay grant ann 5000000""", """
until 90 see ready
wait 1
# a table, a relay beside it, a sunwell beside that; then a mint beside the relay
tap 1
aim -1.5 101 -2.5
click right
wait 0.6
tap 2
aim -0.5 101 -2.5
click right
wait 0.6
tap 3
aim 0.5 101 -2.5
click right
wait 0.6
tap 8
until 20 see 5 000 
wait 1
shot works-table
# learn hemite, then fill the phial
tap 5
aim -1.5 101.6 -2.2
click right
until 8 see Your satchel
on #feed.4
wait 0.3
click left
until 8 see Learned
tap escape
wait 0.3
tap 6
aim -1.5 101.6 -2.2
click right
until 8 see into the phial
tap 7
# the charm: two taps of jump
wait 4
tap space
wait 0.12
tap space
wait 0.5
hold space
wait 1.2
free space
expect fly = yes
shot flying
move 0 0
tap 8
aim 9.5 101 -9.5
wait 0.5
click right
wait 0.6
shot burst
wait 1
shot burst-after
expect get 9 100 -10 = air
""")


# The plugin is taken away while ann stands in front of its things, and brought back.
AWAY = ("""fill -12 100 -12 12 100 12 bonebrick
    fill -12 101 -12 12 106 12 air
    time 0.4
    as ann tp 0.5 101 1.5
    set -2 101 -3 assay_table
    set -1 101 -3 zenith_sunwell
    set 0 101 -3 copper_relay
    set 1 101 -3 mint
    set 2 101 -3 hemite_block
    set 3 101 -3 crusher
    put 3 101 -3 hemite_ore 5
    as ann give swayrod 1
    as ann give hemite 3
    as ann give loft_charm 1""", """
until 90 see ready
wait 1
tap 8
aim 0.5 101.2 -2.5
wait 1
shot away-1-with
until 60 see sleeps until it is back
wait 1.5
shot away-2-without
tap 1
wait 0.5
tap e
wait 0.6
on #slot 0
wait 0.5
expect see asleep until assay is back
shot away-3-bag
tap escape
expect get -2 101 -3 = assay_table
expect get 1 101 -3 = mint
until 120 see everything awake
wait 2
shot away-4-back
""")

def away():
    links = [f"{HOME}/s/plugins/{p}" for p in ("assay", "foundry.blood")]
    until(lambda: "away-1-with" in " ".join(os.listdir(f"{HOME}/ann/shots")) if os.path.isdir(f"{HOME}/ann/shots") else False, "ann has looked at it all", 40)
    to = [os.readlink(l) for l in links]
    for l in links: os.unlink(l)
    until(lambda: "0 plugins" in ask("s", "plugins"), "both plugins are gone", 10)
    r = ask("s", "unit 3 101 -3")
    check("hemite_ore" in r, f"the crusher still holds its ore: {r[:160]}")
    until(lambda: any("away-3" in f for f in os.listdir(f"{HOME}/ann/shots")), "ann has seen them asleep", 40)
    for l, t in zip(links, to): os.symlink(t, l)
    until(lambda: "assay v1: running" in ask("s", "plugins"), "the plugin is back", 90)
    # The server itself says so only once it has run for ten seconds.
    until(lambda: (ask("s", "say everything awake"), time.sleep(1.5), "away-4" in " ".join(os.listdir(f"{HOME}/ann/shots")))[2], "ann sees them awake", 40)


# A workshop to look at, and a creature whose body is a model.
LOOK = ("""fill -12 100 -12 12 100 12 bonestone
    fill -7 100 -7 7 100 -3 gloam_tile
    fill -12 101 -12 12 108 12 air
    fill -6 101 -7 6 103 -7 gloam_brick
    fill -2 101 -7 2 103 -7 gloam_glass
    set -6 104 -7 cinder_lamp
    set 6 104 -7 cinder_lamp
    set -4 101 -4 assay_table
    set -3 101 -4 copper_relay
    set -2 101 -4 sunwell
    set 0 101 -4 bright_sunwell
    set 1 101 -4 gloam_relay
    set 2 101 -4 mint
    set 4 101 -4 zenith_sunwell
    set 5 101 -4 cinder_relay
    set 6 101 -4 grand_mint
    set -6 101 -4 cinder_block
    set -7 101 -4 violet_cinders
    defmodel strider body at=8,9,8 skin=leather color=7a5a8a box=4,8,3,12,14,14 box=5,14,4,11,15,13/skin=metal/color=57d8c8/glow=0.5
    defmodel strider head on=body at=8,13,3 when=look skin=leather color=8a6a9a box=5,12,-2,11,17,4 box=6,14,-2.4,7.4,15.4,-2/color=8af0dc/glow=1 box=8.6,14,-2.4,10,15.4,-2/color=8af0dc/glow=1
    defmodel strider fl at=5,8,5 swing=x:32:1 when=walk skin=horn color=4a3a5a box=4,0,4,6,8,6
    defmodel strider fr at=11,8,5 swing=x:32:1:0.5 when=walk skin=horn color=4a3a5a box=10,0,4,12,8,6
    defmodel strider bl at=5,8,12 swing=x:32:1:0.5 when=walk skin=horn color=4a3a5a box=4,0,11,6,8,13
    defmodel strider br at=11,8,12 swing=x:32:1 when=walk skin=horn color=4a3a5a box=10,0,11,12,8,13
    defmob strider model=strider speed=0.3 size=1 hp=20 color=7a5a8a
    time 0.31
    as ann tp 0.5 101 2.5
    spawn strider 1 101 -1
    spawn strider -2 101 -1
    as ann give swayrod 1
    as ann give burst_rod 1""", """
until 90 see ready
wait 1
tap 1
aim 0.5 101.6 -3.5
wait 1
shot look-day
aim -1.5 101.8 -3.5
move 1 0
wait 0.6
move 0 0
tap 2
wait 0.6
shot look-near
tap e
wait 0.6
shot look-bag
tap escape
""")


# Someone else's ground, who may use the strong things, and how the gear bites.
LAND = ("""fill -16 100 -16 16 100 16 bonestone
    fill -16 101 -16 16 108 16 air
    fill -8 101 -6 -4 103 -6 bonestone
    fill 4 101 -10 8 105 -6 bonestone
    as ann tp 0.5 101 0.5
    as ann give swayrod 1
    as ann give burst_rod 1
    as ann give red_phial 1
    as ann give gloam_maul 1
    as ann give assay_table 1
    assay grant ann 900000""", """
until 90 see ready
wait 1
tap 5
aim 0.5 101 -3.5
click right
wait 0.8
tap 3
aim 0.5 101.6 -3.2
click right
until 8 see into the phial
# the wall to the left is bea's: neither the rod nor the burst may change it
tap 1
walk -5.5 -1.5
aim -5.5 101.5 -5
wait 0.6
click right
until 5 see This ground is bea's
shot land-hers
expect get -6 101 -6 = bonestone
tap 2
walk 0.5 0.5
aim -5.5 101.5 -5
wait 0.5
click right
wait 1
expect get -6 101 -6 = bonestone
# the block to the right is nobody's
tap 1
walk 5.5 -2.5
aim 5.5 101.5 -5
wait 0.6
click right
wait 1
expect get 5 101 -6 = ashsand
tap 4
walk 5.5 -3.5
dig 6 103 -6 8
wait 0.5
shot land-maul
expect get 5 103 -6 = air
expect get 7 104 -6 = air
expect get 6 103 -7 = bonestone
until 20 see only operators now
tap 2
aim 7.5 101.5 -9.9
walk 5.5 3.5
aim 6.5 101.5 -6
wait 0.4
click right
until 6 see Only operators may use this here
expect get 6 101 -6 = bonestone
""")


def bea_owns():
    """Bea comes by, claims the ground to the left, and goes home."""
    open(f"{HOME}/bea.play", "w").write("until 60 see that is yours\n")
    bea = start("bea", "--script", f"{HOME}/bea.play", "--join", f"127.0.0.1:{PORT}", "--name", "bea", "--radius", "3", "--size", "480,300")
    until(lambda: "bea" in ask("s", "who"), "bea is here", 60)
    ask("s", "as bea tp -6.5 101 -6.5")
    r = ""
    for l in ("as bea plot add hers 4", "plot list"): r = ask("s", l)
    check("hers: bea's" in r, f"bea has ground: {r}")
    until(lambda: (ask("s", "say that is yours"), time.sleep(1), bea.poll() is not None)[2], "bea goes home", 30)


# A mint makes what it is told; charms lend what they say, and stop when the phial is empty.
MINT = ("""fill -12 100 -12 12 100 12 bonebrick
    fill -12 101 -12 12 106 12 air
    fill -12 101 6 12 101 12 bonebrick
    set 0 101 -3 mint
    set 2 101 -3 assay_table
    as ann tp 0.5 101 0.5
    as ann give hemite 2
    as ann give coal 64
    as ann give stride_charm 1
    as ann give ledge_charm 1
    as ann give clear_phial 1
    assay grant ann 900
    role ann operator""", """
until 90 see ready
wait 1
tap 8
aim 2.5 101.6 -2.5
click right
until 10 see Your satchel
on #feed.0
click right
until 8 see Learned
tap escape
wait 0.4
tap 5
aim 2.5 101.6 -2.5
click right
until 8 see into the phial
# coal goes in, hemite comes out
tap 1
aim 0.5 101.6 -2.5
click right
until 8 see choose
on choose
click left
wait 0.3
run put 0 101 -3 coal 40
wait 6
shot mint-made
tap escape
until 4 see The mint makes hemite now
# up a whole block without a jump, on the ledge charm
shot mint-walk
walk 0.5 7.5 12
shot mint-ledge
expect pos = y=102
tap 3
wait 0.3
click right
wait 1
shot mint-nudge
until 6 see stride charm sleeps
click right
until 6 see stride charm wakes
# poured back into the table, the phial is empty and the charms stop
run tp 0.5 101 0.5
wait 1
tap 5
aim 2.5 101.6 -2.5
wait 0.5
click right
until 60 see Your charms are still
shot mint-dry
""")


def worth():
    """What things are worth, on a server alone, as others change what can be made."""
    price = lambda i: ask("s", f"assay {i}")
    fine = lambda: ask("s", "assay check").startswith("ok")
    was = price("coal")
    check("gives" in was and "gives" in price("crusher"), f"another plugin's machine has a worth: {price('crusher')}")
    ask("s", "defitem glimmer color=ff00ff"); ask("s", "defitem glimmet color=ff00ff")
    check("no worth" in price("glimmer"), "what nobody can make has none")
    ask("s", "defrecipe glimmer 1 = coal 3")
    until(lambda: "gives" in price("glimmer") and fine(), "made of coal, it has one", 20)
    # Round trips that gain: one by itself, one through two others.
    ask("s", "defrecipe coal 4 = glimmer 1"); ask("s", "defrecipe glimmet 2 = hemite 1"); ask("s", "defrecipe hemite 3 = glimmet 2")
    until(lambda: fine() and ("no worth" in price("hemite") or "gives" in price("hemite")), "still no way gains", 30)
    print("     ", ask("s", "plugins")[:300])
    print("     ", *(price(i) for i in ("coal", "glimmer", "hemite", "glimmet", "copper_ingot")), sep="\n      ")
    ask("s", "assay set petal 77"); check("gives 77 " in price("petal"), f"set by hand: {price('petal')}")
    check(fine(), "and still none gains")
    ask("s", "assay set petal none"); check("gives 77 " not in price("petal") and fine(), f"and left to itself again: {price('petal')}")


def main(part):
    shutil.rmtree(HOME, ignore_errors=True)
    for w in ("s", "ann", "bea"): os.makedirs(f"{HOME}/{w}/plugins")
    for p in ("assay", "foundry.blood"): os.symlink(f"{ROOT}/plugins/{p}", f"{HOME}/s/plugins/{p}")
    for d in ("sdk", "docs"): os.symlink(f"{ROOT}/{d}", f"{HOME}/s/{d}")
    start("s", "--server", "--seed", "41", "--world", "assay", "--fresh", "--bind", "127.0.0.1", "--port", str(PORT))
    # The other plugin too: they start in any order, and a machine has no worth before whoever brings it runs.
    until(lambda: all(f"{p} v1: running" in ask("s", "plugins") for p in ("assay", "foundry")), "the plugin is built and runs", 90)
    if "running" not in (r := ask("s", "plugins")): print("     ", r[:400])
    r = ask("s", "assay check")
    check(r.startswith("ok"), f"no way gains: {r[:200]}")
    if part is WORTH: return worth()
    open(f"{HOME}/ann.play", "w").write(open(sys.argv[2]).read() if len(sys.argv) > 2 and sys.argv[2].endswith(".play") else part[1])
    ann = start("ann", "--script", f"{HOME}/ann.play", "--join", f"127.0.0.1:{PORT}", "--name", "ann", "--radius", "5", "--size", "1280,720")
    until(lambda: "ann" in ask("s", "who"), "ann is here", 60)
    if part is LAND: bea_owns()
    for l in ["time 0.35"] * (part is TABLE) + part[0].splitlines() + ["say ready"]:
        r = ask("s", l.strip())
        if "error" in r: check(False, f"{l.strip()}: {r}")
    if part is AWAY: away()
    if part is MINT:
        until(lambda: os.path.exists(f"{HOME}/ann/shots/mint-made.png"), "the mint has worked", 60)
        r = ask("s", "unit 0 101 -3"); check("hemite" in r and "costs" in r, f"coal became hemite: {r[:300]}")
    if part is LAND:
        until(lambda: os.path.exists(f"{HOME}/ann/shots/land-maul.png") or ann.poll() is not None, "ann has dug", 90)
        r = ask("s", "plugin config assay strong operator"); check(r.startswith("ok"), f"a setting: {r}")
        time.sleep(1); ask("s", "say only operators now")
    if part is LOOK: r = ask("s", "as ann mobs"); check("strider" in r, f"the striders stand there: {r[:300]}")
    ann.wait(timeout=90)
    log = open(f"{HOME}/ann/log").read()
    print("\n".join(l for l in log.splitlines() if "FAIL" in l))
    check(ann.returncode == 0 and "FAIL" not in log, "everything ann tried worked")


WORTH = ("", "")
PARTS = {"table": TABLE, "works": WORKS, "away": AWAY, "look": LOOK, "land": LAND, "mint": MINT, "worth": WORTH}
try: main(PARTS.get(sys.argv[2], TABLE) if len(sys.argv) > 2 else TABLE)
finally:
    for p in running[::-1]:
        if p.poll() is None: p.send_signal(signal.SIGINT)
    for p in running:
        try: p.wait(10)
        except subprocess.TimeoutExpired: p.kill()
if not bad and sys.argv[2:] == ["worth"]: shutil.rmtree(HOME, ignore_errors=True)
sys.exit(bad > 0)
