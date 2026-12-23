#!/usr/bin/env python3
"""svg.py OUT.svg   The game's name (wordmark.txt) as an SVG shape, for the website. Parts as make.c reads them:
`p` is a filled outline, `-p` cuts a hole, `@` moves what follows to the right."""
import re, sys, pathlib
rows = [l for l in (pathlib.Path(__file__).with_name("wordmark.txt")).read_text().splitlines() if l and l[0] != "#"]
_, wide, high = rows[0].split()
d = []
for row in rows[1:]:
    at, rest = row.split(None, 1)
    dx = int(at[1:])
    for part in re.findall(r"-?p((?: +-?\d+)+)", rest):
        n = [int(v) for v in part.split()]
        d.append("M" + "L".join(f"{n[i] + dx} {n[i + 1]}" for i in range(0, len(n), 2)) + "Z")
pathlib.Path(sys.argv[1]).write_text(
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {wide} {high}"><title>Bloodcraft</title>'
    f'<path fill="currentColor" fill-rule="evenodd" d="{"".join(d)}"/></svg>\n')
