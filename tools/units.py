#!/usr/bin/env python3
"""Checks that every texture unit has one user and one name: the list UNITS in game/native/gfx.c. Two users of one unit
show each other's pictures, and OpenGL says nothing."""
import collections, glob, os, re, sys

os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
bad = []
source = open("game/native/gfx.c").read()
table = re.search(r"#define UNITS\(X\)(.*?)\n(?!  X\()", source, re.S)[1]
units = [(m[1], int(m[2]), m[3]) for m in re.finditer(r'X\((\w+), (\d+), "(\w*)"\)', table)]
bad += [] if len(units) == table.count("X(") else ["an entry of UNITS isn't X(name, number, \"sampler\")"]
for i, what in [(0, "name"), (1, "unit"), (2, "sampler")]:
    bad += [f"{what} {v} is in UNITS {n} times" for v, n in collections.Counter(u[i] for u in units if u[i] != "").items() if n > 1]
bad += [f"unit {n} ({name}) is more than OpenGL 3.3 promises: 0 to 47" for name, n, _ in units if n > 47]
by_hand, bare = set(), re.compile(r"GL_TEXTURE[1-9]\d*\b(?!_)|GL_TEXTURE0 \+ [A-Z\d]\w*")
for f in sorted(glob.glob("game/native/*.c")):
    if f.endswith("scenes.c"):
        continue    # pictures as numbers
    for n, l in enumerate(open(f), 1):
        code = l.split("//")[0]
        by_hand |= set(re.findall(r'glGetUniformLocation\(\w+, "(\w+)"\)', code))
        bad += [f"{f}:{n}: `{b}`: give it a name in UNITS (game/native/gfx.c)" for b in bare.findall(code)]
samplers = {s: u for _, u, s in units if s}
for f in sorted(glob.glob("game/*.blood")):
    text = open(f).read()
    for names in re.findall(r"uniform \w*sampler\w+ ([\w, ]+);", text):
        for s in names.split(", "):
            if s not in samplers and s not in by_hand:
                bad.append(f"{f}: the sampler `{s}` has no unit in UNITS (game/native/gfx.c), so it reads unit 0")
    bad += [f"{f}: `{s}` is a sampler: its unit comes from UNITS, not from Gl.int" for s in re.findall(r'Gl\.int\("(\w+)"', text) if s in samplers]
print("\n".join(f"! {b}" for b in bad) or f"ok: {len(units)} texture units, each with one user")
sys.exit(bool(bad))
