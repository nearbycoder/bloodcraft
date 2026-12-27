#!/usr/bin/env python3
"""A drawing chip that does something else than it is told, one fault at a time: the game has to notice at the start and paint another way,
so that the land looks as it should. BLOODCRAFT_SPOIL names the fault, see game/native/es.c.

    python3 tests/play/painters.py [FAULT...]     about half a minute; pictures land in .build/play/painters-FAULT/shots
"""
import os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, f"{ROOT}/tools")
from play import patch

# `refuse` turns down single shaders, and their pictures are mixed from two colors while the check itself finds nothing else.
# What goes wrong, how painting and moving go on then, and how far from the right picture the land may be on average, of 255.
FAULTS = {"right": (0, 0, 0), "blit": (0, 1, 6), "copy": (0, 0, 6), "glass": (0, 0, 6), "first": (0, 2, 6), "mips": (1, 0, 10), "layer": (3, 0, 10), "two": (7, 0, 10), "float": (11, 0, 10),
          "draw": (17, 0, 45), "refuse": (0, 0, 45), "gate": (0, 0, 255), "cut": (0, 0, 6)}
PLAY = """# options: --creative --size 960,540
wait 2
run time 0.35
run weather clear
wait 3
shot land
tap e
wait 1.5
expect see everything
shot things
"""
# After a look through a gate the land has to be whole again, though the chip goes on cutting it at the gate's plane.
GATE = """# options: --creative --size 960,540
wait 2
run time 0.35
run weather clear
run fill 2 60 -12 14 70 14 air
run fill 2 59 -12 14 59 14 bonestone
run tp 8.5 60.1 9.5
run gate 8 60 0 eye
wait 1
look 8.5 61.6 0 0.4
until 30 beyond = ready
wait 1
aim 28.5 58 40
wait 3
shot land
"""


def start(fault):
    os.makedirs(f"{ROOT}/.build/painters", exist_ok=True)
    f = f"{ROOT}/.build/painters/painters-{fault}.play"
    open(f, "w").write(GATE if fault in ("gate", "cut") else PLAY)
    env = dict(os.environ, BLOODCRAFT_ES="1", BLOODCRAFT_SPOIL="" if fault in ("right", "gate") else fault)
    return subprocess.Popen([sys.executable, f"{ROOT}/tools/play.py", f], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def look(fault, name="land"):
    return patch(f"{ROOT}/.build/play/painters-{fault}/shots/{name}.png", 0, 270, 960, 420)


def main():
    names = sys.argv[1:] or list(FAULTS)
    names = ["right"] + ["gate"] * ("cut" in names) + [n for n in names if n not in ("right", "gate")]
    bad, said = 0, {}
    for i in range(0, len(names), 5):    # a few at a time, or none of them gets anywhere
        going = {n: start(n) for n in names[i:i + 5]}
        said.update({n: (p.communicate()[0], p.returncode) for n, p in going.items()})
    good = look("right")
    for n in names:
        out, code = said[n]
        way, move, most = FAULTS[n]
        m = re.search(r"painting: way (\d+), moving by way (\d+)", out)
        far = sum(abs(a - b) for a, b in zip(look("gate") if n == "cut" else good, look(n))) / len(good)
        ok = (code == 0 or n == "refuse") and m and (int(m[1]), int(m[2])) == (way, move) and far <= most
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {n}: way {m and m[1]}, moving {m and m[2]}, {far:.1f} from the right picture", flush=True)
        if code and n != "refuse":
            print("\n".join(l for l in out.splitlines() if "FAIL" in l))
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
