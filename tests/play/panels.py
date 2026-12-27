#!/usr/bin/env python3
"""Every screen that holds things, opened by hand, with a picture of each: tools/x panels [PART...]

    TAG=after SIZE=1920,1080 SCALE=1.5 LIGHT=1 tests/play/panels.py [strip|sign|satchel|forge|pot|crate|cart|bags|gate|machines|store|page|creative]

Pictures land in .build/play/panels-TAG/shots. BLOODCRAFT_GAME takes another build, to compare two.
"""
import os, re, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import play

TAG, SIZE, SCALE = os.environ.get("TAG", "now"), os.environ.get("SIZE", "1280,720"), os.environ.get("SCALE", "1")
PARTS = "strip sign satchel forge pot crate machines store page cart bags gate creative".split()
PAGE = '''
namespace stall
pub fn on_event(e: sdk.Event) needs { sdk.Game } {
    if e.is("load") { sdk.command("stall", "guest", "opens the stall") }
    if e.is("command") && e.arg(0) == "stall" { open(e.arg(1)) }
}
fn open(who: str) needs { sdk.Game } {
    let _ = sdk.show(who, "stall", """
        page width=460
        title "The smith's stall"
        text "Four coal buys a blade. The smith takes old iron as well, and pays in teeth." color=ffcf9a
        slots 6
            slot a bone_blade:1
            slot b hemite_pick:1
            slot c coal:12
            slot d ribwood:99
            slot e loam:0
            slot f bone_helm:1
        input name "What should I call you?" value=${sdk.quote(who)}
        choice size "small|middling|large" value=middling
        slider haste "Haste" value=3 from=1 to=5 step=1
        toggle gift "Wrap it as a gift" value=yes
        bar 0.4 "Your standing with the smith" color=ffa050
        list wares height=96
            item one "Bone blade" icon=bone_blade note="4 coal" chosen=yes
            item two "Hemite pick" icon=hemite_pick note="9 teeth"
            item three "Coal" icon=coal note="1 tooth"
        row
            button buy "Buy" icon=bone_blade tone=ember
            button leave "Leave" tone=quiet
            button burn "Burn it all" tone=danger
        """)
}
'''


def foundry():
    """The definitions of the foundry plugin, as the commands they are."""
    t = open(f"{play.ROOT}/plugins/foundry.blood").read()
    return [l.strip() for b in re.findall(r'"""(.*?)"""', t, re.S) for l in b.splitlines() if l.strip().startswith("def")]


def main():
    want = [a for a in sys.argv[1:] if a in PARTS] or PARTS
    creative = want == ["creative"]
    # These need a satchel or a world of their own, so each is played by itself.
    failed = False
    for part in ("creative", "bags", "gate"):
        if part in want and len(want) > 1:
            want.remove(part)
            tag = TAG if part == "creative" else f"{TAG}-{part}"
            failed |= os.system(f"TAG='{tag}' {sys.executable} {os.path.abspath(__file__)} {part}") != 0
    home = f"{play.ROOT}/.build/play/panels-{TAG}{'-all' if creative else ''}"
    os.makedirs(home, exist_ok=True)
    open(f"{home}/settings", "w").write(f"scale {SCALE}\nhints false\n")
    if "page" in want:
        os.makedirs(f"{home}/plugins", exist_ok=True)
        open(f"{home}/plugins/stall.blood", "w").write(PAGE)
    g = play.Game(os.path.basename(home), *(["--creative"] if creative else []), size=SIZE, keep=True)
    g.do("wait 1.5")
    g.cmd("appearance light" if os.environ.get("LIGHT") else "appearance dark")
    if creative:
        for l in foundry(): g.cmd(l)
        g.do("tap e; wait 0.5; shot all; tap /; type coal; wait 0.3; on #ware coal; wait 0.4; shot tip; tap escape; wait 0.2; on Tools; click; wait 0.3; shot tools; on All; click; tap /; type bone; wait 0.3; shot search; tap escape; wait 0.2; tap escape")
        return done(g, failed)
    g.cmd("rule difficulty calm", "time 0.3", "weather clear")
    x, y, z = g.pos()
    # A flat place to stand, so every picture has the same behind it.
    g.cmd(f"fill {x-6} {y-1} {z-6} {x+6} {y-1} {z+6} loam", f"fill {x-6} {y} {z-6} {x+6} {y+5} {z+6} air")
    for i, l in enumerate("bone_pick 1,ribwood 99,ribwood 37,coal 48,bonestone 99,raw_copper 24,raw_iron 31,ribplank 40,splinter 12,marrow 6,bone_helm 1,bone_plate 1,hemite_pick 1,raw_tin 16,bulbroot 5".split(",")):
        g.cmd(f"give {l}")
    if "bags" in want: g.cmd("give hodder_bags 1")
    if any(p in want for p in ("machines", "crate", "store")):
        for l in foundry(): g.cmd(l)
        g.cmd("give circuit 6", "give hemite_ore 30", "give haste_core 2")

    def face(block, *setup, wait=0.6):
        g.cmd(f"set {x} {y} {z-2} air", f"set {x} {y} {z-2} {block}")
        g.do("wait 0.3")
        for l in setup: g.cmd(l.replace("@", f"{x} {y} {z-2}"))
        g.do(f"aim {x+.5} {y+.4} {z-1.5}; click right; wait {wait}")

    if "satchel" in want:
        g.do("tap e; wait 0.5; shot satchel; on #slot 0; wait 0.5; shot tip; on #slot 1; click; wait 0.1; on #slot 20; wait 0.2; shot held; click; wait 0.2")
        g.do("on #recipe bone pick; click; wait 0.5; shot recipe; click right; wait 0.1; on #slot 1; tap r; wait 0.4; shot goes-into; tap escape; wait 0.3")
    if "strip" in want:
        # Movement, a frame at a time: a stack that flies, one lifted and carried, and the card changing.
        g.do("tap e; wait 0.5; on #slot 4; wait 0.2; hold shift; press left; film fly 12; release left; free shift; wait 0.3")
        g.do("on Tools; film tabs 8; click; film shelf 8; on #slot 2; click; wait 0.3; point 0.24 0.3; film carry 12; click; wait 0.3; tap escape; wait 0.3")
    if "sign" in want:
        g.cmd("give ribplank_sign 1"); g.do("wait 0.2")
        g.cmd(f"set {x} {y} {z-2} air", f"set {x} {y} {z-2} ribplank_sign")
        g.do(f"wait 0.3; aim {x+.5} {y+.5} {z-1.5}; click right; wait 0.5; shot sign; type The bakery opens at dusk; wait 0.2; shot sign-text; tap enter; wait 0.4; shot sign-world")
    if "forge" in want:
        face("forge"); g.do("shot forge")
        g.do("on #recipe copper ingot; click; wait 0.2; on Smelt 5; click; wait 1.6; shot forge-busy; on Setup; click; wait 0.4; shot forge-setup; tap escape; wait 0.3")
    if "pot" in want:
        face("cook_pot"); g.do("shot pot; on #slot 3; wait 0.2; tap e; wait 0.3")
    if "crate" in want:
        face("crate", "put @ coal 40", "put @ ribwood 12"); g.do("shot crate; tap e; wait 0.3")
    if "machines" in want:
        for m, setup in (("crusher", ["put @ hemite_ore 20", "power @ 600"]), ("kiln", []), ("alloyer", ["put @ copper_ingot 9"]), ("generator", ["put @ coal 9"]), ("grindstone", ["put @ raw_iron 9"]), ("washer", []), ("rib_arm", []), ("scribe", []), ("spirit_engine", [])):
            face(m, *setup, wait=1.0); g.do(f"shot {m}")
            if m == "crusher": g.do("on Makes; click; wait 0.3; shot crusher-makes; on Setup; click; wait 0.3; shot crusher-setup")
            g.do("tap escape; wait 0.3")
    if "store" in want:
        g.cmd(f"fill {x-1} {y} {z-3} {x+1} {y} {z-3} sinew_link", f"set {x+1} {y} {z-2} store_heart", f"set {x-1} {y} {z-2} vault", f"power {x+1} {y} {z-2} 8000")
        face("desk", wait=1.2); g.do("shot desk-empty; on Put all in; click; wait 1; shot desk; tap escape; wait 0.3")
    if "page" in want:
        who = g.cmd("who").split()[1]
        for _ in range(30):
            if "error" not in g.cmd(f"as {who} stall")[:6]: break
            time.sleep(1)
        g.do("wait 1; shot page; tap escape")
    if "cart" in want:
        g.cmd("defvehicle barrow drive=cart seats=0 hold=12", f"set {x} {y} {z-2} air", f"park barrow {x} {y} {z-2}")
        g.do(f"wait 0.6; aim {x+.5} {y+.4} {z-1.5}; click right; wait 0.5; shot cart; expect see Barrow; expect hidden search the shelves; tap e; wait 0.3")
        g.cmd("wreck 1")
    if "bags" in want:
        g.cmd(f"set {x} {y} {z-2} air")
        beast = re.findall(r"\d+", g.cmd(f"spawn hodder {x+.5} {y} {z-2} ids=yes"))[-1]
        g.cmd("tame 8", f"mob {beast} slow 60")
        g.do(f"tap e; wait 0.4; on #slot 15; wait 0.2; tap 1; wait 0.3; tap escape; wait 0.3; tap 1; wait 0.2; aim {x+.5} {y+1} {z-1.5}; click right; wait 0.8; tap 8; wait 0.2; click right; wait 0.8; hold shift; on #slot 1; click; free shift; wait 0.5; shot bags; tap escape; wait 0.3")
        g.cmd(f"mob {beast} gone")
    if "gate" in want:
        g.cmd(f"tp {x+.5} {y+.1} {z+4.5}", f"gate {x} {y} {z} needle")
        g.do(f"wait 0.5; aim {x+.5} {y+3.5} {z+.9}; wait 0.2; click right; until 10 see Name this gate; wait 0.5; type Old Road; wait 0.2; shot gate; tap escape; wait 0.3")
    done(g, failed)


def done(g, failed):
    g.quit()
    print(f"pictures in {g.home}/shots", flush=True)
    sys.exit(1 if g.failures or failed else 0)


main()
