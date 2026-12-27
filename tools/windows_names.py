#!/usr/bin/env python3
"""windows_names.py [FOLDER]   Would our C link on Windows? Takes a second and needs only a C compiler, on any system.

Two mistakes compile everywhere and are first seen when Windows links the game:
  an OpenGL call newer than 1.1 that isn't in the list of game/native/gl_win.h
  a function of ours, named in a *.blood file or called from C, that no file defines where _WIN32 is set
So every C file goes through the preprocessor as Windows would see it, with system headers left empty, and what is defined there is
compared with what is asked for. It can't see a call to a system function Windows lacks; tools/other_systems.py can, with clang and headers it fetches once."""
import concurrent.futures, os, re, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent.parent).resolve()
# What Windows' own opengl32.dll has, which stopped at 1.1.
OLD = set("""Accum AlphaFunc AreTexturesResident ArrayElement Begin BindTexture Bitmap BlendFunc CallList CallLists Clear ClearAccum ClearColor ClearDepth
ClearIndex ClearStencil ClipPlane ColorMask ColorMaterial ColorPointer CopyPixels CopyTexImage1D CopyTexImage2D CopyTexSubImage1D CopyTexSubImage2D CullFace
DeleteLists DeleteTextures DepthFunc DepthMask DepthRange Disable DisableClientState DrawArrays DrawBuffer DrawElements DrawPixels EdgeFlag EdgeFlagPointer
Enable EnableClientState End EndList Finish Flush FrontFace Frustum GenLists GenTextures GetBooleanv GetDoublev GetError GetFloatv GetIntegerv GetPointerv
GetString GetTexImage GetTexLevelParameterfv GetTexLevelParameteriv GetTexParameterfv GetTexParameteriv Hint IndexMask IndexPointer InitNames
InterleavedArrays IsEnabled IsList IsTexture LineStipple LineWidth ListBase LoadIdentity LoadName LogicOp MatrixMode NewList NormalPointer Ortho PassThrough
PixelStoref PixelStorei PixelZoom PointSize PolygonMode PolygonOffset PopAttrib PopClientAttrib PopMatrix PopName PrioritizeTextures PushAttrib
PushClientAttrib PushMatrix PushName ReadBuffer ReadPixels RenderMode Scissor ShadeModel StencilFunc StencilMask StencilOp TexCoordPointer TexImage1D
TexImage2D TexParameterf TexParameterfv TexParameteri TexParameteriv TexSubImage1D TexSubImage2D VertexPointer Viewport""".split())
WORD = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[A-Za-z_]\w*|\S')

def package(text):
    """the C files that Windows compiles for a package, and how its names begin"""
    text = re.sub(r"(?m)^\s*//.*$", "", text); files = []
    for name in ("common", "windows"):
        m = re.search(rf"\b{name}:\s*Link\s*{{(.*?)}}", text, re.S)
        l = m and re.search(r"c_sources:\s*\[(.*?)\]", m[1], re.S)
        files += re.findall(r'"([^"]+)"', l[1]) if l else []
    m = re.search(r"symbols:\s*\[(.*?)\]", text, re.S)
    return files, re.findall(r'"([^"]+)\*"', m[1]) if m else []

def read(c, empty):
    """what a C file defines for others to use, and what it calls: {name: line}, {name: line}"""
    r = subprocess.run([CC, "-E", "-undef", "-nostdinc", "-D_WIN32", "-D_WIN64", "-D__x86_64__", "-I", empty, str(c)], capture_output=True, text=True)
    if r.returncode: sys.exit(f"{c}: {r.stderr.strip()[:600]}")
    at, line, words = "", 0, []
    for row in r.stdout.splitlines():
        m = re.match(r'#\s*(?:line\s+)?(\d+)\s+"(.*?)"', row)
        if m: line, at = int(m[1]) - 1, m[2]; continue
        line += 1
        if not row.startswith("#"): words += [(w, at, line) for w in WORD.findall(row)]
    has, asks, deep, inner, start = {}, {}, 0, 0, 0    # start: where the present declaration at the outside began
    words.append((";", at, line))
    def kept(i):    # variables: named at the outside, and not only promised
        head = [x[0] for x in words[start:i + 1]]
        if not {"extern", "static", "typedef"} & set(head): has.update((a, f"{f}:{n}") for a, b in zip(head, head[1:]) if b in ("=", ";", ",", "[", ")") and a[0].isalpha())
    for i, (w, f, n) in enumerate(words):
        if w == "{":
            if deep == inner == 0 and i and words[i - 1][0] == ")":    # a body: the name stands before the first bracket
                head = [x[0] for x in words[start:i]]
                if "static" not in head:
                    k = next((k for k in range(1, len(head)) if head[k] == "(" and re.match(r"[A-Za-z_]", head[k - 1]) and not head[k - 1].startswith("__")), 0)
                    if k: has[head[k - 1]] = f"{f}:{n}"
            elif deep == inner == 0: kept(i)
            deep += 1
        elif w == "}":
            deep -= 1
            if deep == 0: start = i + 1
        elif w == "(": inner += 1
        elif w == ")": inner -= 1
        elif w == ";" and deep == 0: kept(i); start = i + 1
        elif deep and w[0].isalpha() and words[i + 1][0] == "(" and words[i - 1][0] not in (".", ">"): asks.setdefault(w, f"{f}:{n}")
    if deep or inner: sys.exit(f"{c}: brackets don't match as Windows sees it")
    return has, asks

CC = os.environ.get("CC") or next((c for c in ("cc", "clang", "gcc") if subprocess.run(["sh", "-c", f"command -v {c}"], capture_output=True).returncode == 0), None)
if not CC: sys.exit("windows_names: needs a C compiler")
bad, jobs, begin = [], [], {"win_gl": "game"}; named = []    # win_gl: a call that is renamed in gl_win.h but not in its list
with tempfile.TemporaryDirectory() as empty, concurrent.futures.ThreadPoolExecutor(6) as pool:
    for p in sorted(ROOT.glob("*/package.blood")):
        files, starts = package(p.read_text())
        if not files or p.parent.name in ("phone", "web"): continue    # for phones alone, and for browsers
        for s in starts: begin[s] = p.parent.name
        jobs += [p.parent / f for f in files]
        for b in p.parent.rglob("*.blood"):
            for n, row in enumerate(b.read_text().splitlines(), 1):
                m = re.search(r'\bfn \w+\s*\(.*=\s*"(\w+)"\s*(?://.*)?$', row)
                if m and m[1].startswith(tuple(starts)): named.append((m[1], f"{b}:{n}"))
    for c in jobs:    # an empty file for each header that isn't ours
        todo, seen = [c], set()
        while todo:
            f = todo.pop()
            if f in seen: continue
            seen.add(f)
            for q, h in re.findall(r'(?m)^\s*#\s*include\s*([<"])([^>"]+)', f.read_text()):
                if q == '"' and (f.parent / h).exists(): todo.append((f.parent / h).resolve()); continue
                e = Path(empty, h); e.parent.mkdir(parents=True, exist_ok=True); e.touch()
    seen = list(pool.map(lambda c: read(c, empty), jobs))
has = {n for h, _ in seen for n in h}
short = lambda at: at.replace(f"{ROOT}/", "")
for n, at in named:
    if n not in has: bad.append(f"{short(at)}: {n} has no body on Windows. If it stands inside `#ifndef _WIN32`, its other half is missing.")
said = {n for n, _ in named}
for _, asks in seen:
    for n, at in asks.items():
        if re.match(r"gl[A-Z]", n) and n[2:] not in OLD: bad.append(f"{short(at)}: {n} is newer than OpenGL 1.1, so add it to both lists in game/native/gl_win.h.")
        elif n not in has and n not in said and n.startswith(tuple(begin)): bad.append(f"{short(at)}: {n} is used but has no body on Windows.")
if len(named) < 100 or len(has) < 200: bad.append(f"only {len(named)} names and {len(has)} functions found, so this check no longer reads our files rightly.")
print("\n".join(dict.fromkeys(bad)) or f"Windows would find all of it: {len(named)} names, {len(jobs)} C files"); sys.exit(1 if bad else 0)
