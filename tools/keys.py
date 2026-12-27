#!/usr/bin/env python3
"""Checks docs/CONTROLS.md against the keys the game reads (`hits[N]` and `keys[N]` in game/*.blood),
that no key does two things while playing, and that help lists every command."""
import collections, glob, os, re, sys

os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
NAMES = {**{4 + i: chr(97 + i) for i in range(26)}, **{30 + i: str(i + 1) for i in range(9)}, 39: "0", 40: "enter", 41: "escape", 42: "backspace", 43: "tab", 44: "space",
         45: "-", 46: "=", 47: "[", 48: "]", 51: ";", 52: "'", 53: "`", 54: ",", 55: ".", 56: "/", **{58 + i: f"f{i + 1}" for i in range(12)}, 73: "insert", 74: "home", 75: "pageup", 76: "delete",
         77: "end", 78: "pagedown", 79: "right", 80: "left", 81: "down", 82: "up", 88: "enter", 224: "ctrl", 225: "shift", 226: "alt", 228: "ctrl", 229: "shift"}
used, bad = collections.defaultdict(list), []
CONST = {m[1]: int(m[2]) for f in glob.glob("game/*.blood") for m in re.finditer(r"const (KEY_\w+): u\d+ = (\d+)", open(f).read())}
for f in sorted(glob.glob("game/*.blood")):
    if f.endswith(("script.blood", "_tests.blood")):
        continue
    for n, l in enumerate(open(f), 1):
        code = l.split("//")[0]
        for k in re.findall(r"\b(?:hits|keys)\[(\d+|KEY_\w+)\]", code):
            used[NAMES.get(CONST.get(k) or int(k), k)].append(f"{f}:{n}")
        if m := re.search(r"for i in 0\.\.(\d)u64 .*hits\[30 \+ i\]", code):
            for i in range(int(m[1])):
                used[str(i + 1)].append(f"{f}:{n}")
# Those a player can change are rows of BINDS, by the key they start on.
binds = {m[1]: int(m[2]) for m in re.finditer(r'\("(\w+)", "[^"]*", (\d+)\)', open("game/prefs.blood").read())}
code = "\n".join(l.split("//")[0] for f in glob.glob("game/*.blood") for l in open(f))
bad += [f"`{NAMES.get(k, k)}` ({name}) can be set in Settings but nothing reads it" for name, k in binds.items()
        if NAMES.get(k, str(k)) not in used and not re.search(rf'\b(?:hit|held|key)\((?:\w+, )?"{name}"', code)]
for name, k in binds.items():
    used[NAMES.get(k, str(k))].append(f"BINDS {name}")
text = open("docs/CONTROLS.md").read()
listed = set()
for row in re.findall(r"^\| (.*?) \|", text, re.M):
    for a, b in re.findall(r"`(\d)`-`(\d)`", row):
        listed |= {str(i) for i in range(int(a), int(b) + 1)}
    listed |= set(re.findall(r"`+ ?(.+?) ?`+", row))
bad += [f"`{k}` is read at {v[0]} but is not in docs/CONTROLS.md" for k, v in used.items() if k not in listed]
bad += [f"`{k}` is in docs/CONTROLS.md but nothing reads it" for k in sorted(listed - set(used))]
# One press should do one thing while playing: look at the .Play arm of steer.
main = open("game/main.blood").read()
if "fn steer(" in main and ".Play => {" in main:
    arm = main[main.index(".Play => {", main.index("fn steer(")):]
    end = re.search(r"\n        \.\w+", arm)
    lines = [l.split("//")[0] for l in arm[: end.start() if end else None].splitlines()]
    seen = collections.Counter(int(k) for l in lines for k in set(re.findall(r"\bif [^{]*?\bhits\[(\d+)\]", l)))
    seen += collections.Counter(binds[k] for l in lines for k in set(re.findall(r'\bif [^{]*?\bhit\(hits, "(\w+)"\)', l)) if k in binds)
    bad += [f"`{NAMES.get(k, k)}` does {n} things while playing (game/main.blood, steer)" for k, n in seen.items() if n > 1]
# What the game asks a controller or a finger for is either a key above or one of DEEDS: a slip in a name would go unheard.
deeds = set(re.findall(r'"(\w+)"', re.search(r"const DEEDS: .*?\n\]", open("game/input.blood").read(), re.S)[0]))
asked = set(re.findall(r'\b(?:fresh_deed|begun_deed|held_deed|set\.hit|set\.held)\((?:mut )?[\w.]+, "(\w+)"', code))
bad += [f"nothing is called \"{n}\", which the game asks for: not in BINDS (game/prefs.blood) and not in DEEDS (game/input.blood)" for n in sorted(asked - deeds - set(binds))]
# Every command the world answers to is in its help.
source = open("core/command.blood").read()
told = source[source.index("HELP"): source.index('"""', source.index('HELP: str = """') + 20)]
line = source[source.index("fn Game.run_line("):]
bad += [f"command `{c}` is not in help (core/command.blood)" for c in dict.fromkeys(re.findall(r'\bc == "(\w+)"', line)) if c != "help" and not re.search(rf"\b{c}\b", told)]
print("\n".join(bad) if bad else f"ok: {len(used)} keys match docs/CONTROLS.md")
sys.exit(bool(bad))
