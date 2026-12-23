#!/usr/bin/env python3
"""core_tests.py OUT [PACKAGE...]   Blood runs tests only on the computer it is on. This writes a small workspace in OUT
whose library holds every test of core as a plain function, behind three calls that C can make: how many there are, the
name of one, and run one. A failed `assert` ends the program, so whoever runs them starts one process for each."""
import pathlib, re, shutil, sys

out = pathlib.Path(sys.argv[1]); here = pathlib.Path(__file__).resolve().parents[2]
if out.exists(): shutil.rmtree(out)
(out / "core").mkdir(parents=True); (out / "probe").mkdir()
head = re.compile(r'^test ("(?:\\.|[^"\\])*") (\((\w+): u64\) )?\{')
names = []
for f in sorted((here / "core").glob("*.blood")):
    lines = []
    for line in f.read_text().split("\n"):
        m = head.match(line)
        if m:
            n = len(names); names.append((m[1], bool(m[2])))
            line = f"pub fn trial_{n}({m[3] + ': u64' if m[2] else ''}) {{" + line[m.end():]
        elif line.startswith("test "): sys.exit(f"{f.name}: a test this script can't read: {line}")
        # What only a test block may do: fail with `?`, and leave early or fail while it holds something to be given back.
        line = line.replace("c.skip_value()?", "assert (try c.skip_value()).ok() is .Some(_)")
        if f.name == "crew_tests.blood":
            line = re.sub(r"assert (.+?)(?=; | \}|$)", r"sure(\1)", line.replace("{ assert false; return }", "{ sure(false); continue }"))
        lines.append(line)
    if f.name == "crew_tests.blood": lines.append("fn sure(b: bool) { assert b }")
    # Blood leaves files named _tests out of a build.
    (out / "core" / f.name.replace("_tests", "_trials")).write_text("\n".join(lines))
arms = "\n".join(f"        {i} => {{ {'for s in 1..9u64 { core.trial_%d(s * 7919) }' % i if seeded else 'core.trial_%d()' % i} }}" for i, (_, seeded) in enumerate(names))
table = "\n".join(f"        {i} => {n}" for i, (n, _) in enumerate(names))
(out / "workspace.blood").write_text('Workspace { members: ["core", "probe"] }\n')
(out / "probe/package.blood").write_text('Package { name: "probe", deps: [Dep { name: "core" }], ffi: Ffi { symbols: ["probe_*"] } }\n')
(out / "probe/probe.blood").write_text(f'''namespace probe

fn name_of(i: u32) -> str {{
    match i {{
{table}
        _ => ""
    }}
}}

@export("probe_count") pub fn probe_count() -> u32 {{ {len(names)} }}

@export("probe_name") pub fn probe_name(i: u32, mut o: [u8]) -> u32 {{
    let raw: [u8] = name_of(i)
    let n = std.num.min(raw.len, o.len)
    for k in 0..n {{ o[k] = raw[k] }}
    n.to_u32()
}}

@export("probe_run") pub fn probe_run(i: u32) {{
    match i {{
{arms}
        _ => {{ }}
    }}
}}
''')
print(f"{len(names)} tests")
