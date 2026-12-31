#!/usr/bin/env python3
"""other_systems.py [FOLDER]           Reads our C as Windows, a Mac and an iPhone would, on this computer. Takes seconds.
other_systems.py --blood [FOLDER]   Also has Blood translate the game and bcraft for Windows and the Mac. Takes a minute or two.

Each C file is compiled for each system with that system's headers, and then every name it asks for must be one of ours or one
the system's own libraries have. So it finds what a build there would stop at: a missing call, header or field, a wrong type, a
library that a package.blood forgot. It runs nothing, so how the game behaves there only that system can tell.
Android's headers are read as well when ANDROID_NDK_HOME says where they are.

The headers and lists of names come out of Zig's compiler, which carries them for this purpose: mingw-w64's for Windows and the
ones Apple publishes with its open source. They are fetched once, checked, and kept in the cache folder; none of it is run or
goes into the game. Without a network, clang or SDL's headers this says so and lets you go on."""
import concurrent.futures, fcntl, hashlib, os, re, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

VERSION = "0.17.1"
# The same files as in ziglang.org's own download, compared on 2026-12-23. PyPI never changes or drops a file, and is quick.
URL = "https://files.pythonhosted.org/packages/59/e3/2a34676370a11c36b7cd04ffb2439c1089c0530cf4b01408c77cf7f8d9c3/ziglang-0.17.1-py3-none-manylinux_2_12_x86_64.manylinux2010_x86_64.musllinux_1_1_x86_64.whl"
SUM = "ea6cc5d87b033cf0aedfbc8f9549a908cae6c50ac31f1698188fa48a74524b54"
WANTED = ("include/any-windows-any/", "include/any-darwin-any/", "darwin/", "mingw/lib-common/", "mingw/def-include/", "mingw/COPYING")
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
HERE = CACHE / f"bloodcraft-headers-{VERSION}"

# Mistakes, not matters of taste, so a newer clang with new opinions doesn't stop anybody.
WRONG = """implicit-function-declaration implicit-int int-conversion incompatible-pointer-types incompatible-function-pointer-types return-type format
int-to-pointer-cast pointer-to-int-cast shift-count-overflow constant-conversion literal-conversion uninitialized sometimes-uninitialized macro-redefined
unguarded-availability unguarded-availability-new array-bounds sizeof-pointer-memaccess tautological-constant-out-of-range-compare""".split()
# mingw-w64 has these and Microsoft's compiler doesn't.
NOT_MICROSOFT = "unistd.h dirent.h strings.h sys/time.h sys/param.h sys/file.h pthread.h sched.h semaphore.h getopt.h libgen.h ftw.h".split()

# Microsoft's C library has these too, but in its headers or in the part that goes into each program, so no DLL lists them.
IN_HEADERS = set("atexit in6addr_any".split()) | {f"{v}{n}" for v in ("", "v") for n in "printf fprintf sprintf snprintf wprintf fwprintf swprintf scanf fscanf sscanf wscanf fwscanf swscanf".split()}

# Apple's OpenGL framework is the one part of the Mac whose headers can't be had freely. These are the calls of it that we use, as its
# manual describes them. Need another? Add it here.
CGL = """typedef struct _CGLContextObject *CGLContextObj; typedef struct _CGLPixelFormatObject *CGLPixelFormatObj; typedef int CGLError;
CGLContextObj CGLGetCurrentContext(void); CGLError CGLSetCurrentContext(CGLContextObj); CGLPixelFormatObj CGLGetPixelFormat(CGLContextObj);
CGLError CGLCreateContext(CGLPixelFormatObj, CGLContextObj share, CGLContextObj *); CGLError CGLDestroyContext(CGLContextObj);
"""

def leave(why): print(f"other_systems: NOT CHECKED for Windows, the Mac and iPhones: {why}"); sys.exit(0)

def headers():
    """where they are; fetches them the first time"""
    if HERE.exists(): return HERE
    CACHE.mkdir(parents=True, exist_ok=True)
    with open(CACHE / f"{HERE.name}.lock", "w") as lock:    # several copies of this may start at once
        fcntl.flock(lock, fcntl.LOCK_EX)
        if HERE.exists(): return HERE
        if not shutil.which("curl"): leave("the first time needs curl.")
        part = CACHE / f"{HERE.name}.part"
        print("other_systems: fetching the headers of other systems, 96 MB, this once", flush=True)
        r = subprocess.run(["curl", "-fsSL", "--proto", "=https", "--proto-redir", "=https", "-C", "-", "--connect-timeout", "15", "--max-time", "150", "-o", part, URL], capture_output=True, text=True)
        if r.returncode:
            got = part.stat().st_size >> 20 if part.exists() else 0
            leave(f"the headers couldn't be fetched ({r.stderr.strip() or r.returncode})." + (f" {got} of 96 MB are here, and the next time goes on from there." if got else ""))
        if hashlib.sha256(part.read_bytes()).hexdigest() != SUM: part.unlink(); print("other_systems: what came isn't the file we know, so it was thrown away."); sys.exit(1)
        new = Path(tempfile.mkdtemp(prefix=f"{HERE.name}.", dir=CACHE))
        with zipfile.ZipFile(part) as z:
            for name in z.namelist():
                at = name.removeprefix("ziglang/lib/libc/")
                if name == "ziglang/LICENSE": at = "LICENSE"
                elif at == name or not at.startswith(WANTED): continue
                to = new / at
                if ".." in to.parts or at.endswith("/"): continue
                to.parent.mkdir(parents=True, exist_ok=True); to.write_bytes(z.read(name))
        new.rename(HERE); part.unlink()
    return HERE

def package(p):
    """a package.blood: whom it leans on, and for each system its C files and the libraries it names"""
    text = re.sub(r"(?m)^\s*//.*$", "", p.read_text()); on = {}
    for name in ("common", "windows", "macos", "linux"):
        m = re.search(rf"\b{name}:\s*Link\s*{{(.*?)}}", text, re.S)
        lists = {k: re.findall(r'"([^"]+)"', v) for k, v in re.findall(r"(\w+):\s*\[(.*?)\]", m[1], re.S)} if m else {}
        on[name] = [p.parent / f for f in lists.get("c_sources", [])], lists.get("libs", [])
    return re.findall(r'Dep\s*{\s*name:\s*"(\w+)"', text), on

def dll_names(libc, libs):
    """what the DLLs of these libraries give, by mingw-w64's lists; not what mingw-w64 adds to them"""
    has = set()
    for lib in libs:
        f = next((f for f in (libc / f"mingw/lib-common/{lib}.def", libc / f"mingw/lib-common/{lib}.def.in") if f.exists()), None)
        if not f: sys.exit(f"other_systems: no list of names for {lib}, which a package.blood names for Windows")
        text = f.read_text()
        if f.suffix == ".in": text = subprocess.run([CLANG, "-E", "-P", "-w", "-xc", "-undef", "-D__x86_64__", "-I", libc / "mingw/def-include", f], capture_output=True, text=True, check=True).stdout
        for row in text.split("EXPORTS", 1)[1].splitlines():
            m = re.match(r"\s*([A-Za-z_]\w*)(?:@\d+)?\s*(?:DATA)?\s*(?:;.*)?$", row)    # `name = other` is an addition
            if m: has.add(m[1])
    return has

def mac_names(libc):
    has = set()
    for on, names in re.findall(r"targets:\s*\[([^\]]*)\]\s*(?:[\w-]*symbols):\s*\[([^\]]*)\]", (libc / "darwin/libSystem.tbd").read_text()):
        if "arm64e-macos" in on or "arm64-macos" in on: has.update(n.strip().strip("'").removeprefix("_") for n in names.split(","))
    return has

def mac_gl(flags):
    """the calls of OpenGL up to 4.1, where a Mac stops. SDL's header promises later ones as well, and only linking would tell."""
    r = subprocess.run([CLANG, *flags, *(f"-DGL_VERSION_4_{n}" for n in range(2, 7)), "-DGL_GLEXT_PROTOTYPES", "-E", "-P", "-xc", "-"], input="#include <SDL3/SDL_opengl.h>\n#include <SDL3/SDL_opengl_glext.h>\n", capture_output=True, text=True, check=True)
    return {n for n in re.findall(r"\b(gl[A-Z]\w*)\s*\(", r.stdout) if not re.search(r"[A-Z]{2,}$", n) or re.search(r"[a-z]\dD$", n)}

def symbols(ir):
    """the names a piece of LLVM's text defines for others, and those it asks for"""
    has, asks = set(), set()
    for row in ir.splitlines():
        if row.startswith(("define ", "declare ")):
            m = re.search(r'@("[^"]+"|[\w.$-]+)\(', row)
            if not m or re.match(r"define (internal|private) ", row): continue
            (has if row[2] == "f" and " available_externally " not in row else asks).add(m[1].strip('"'))
        elif row[:1] == "@":
            m = re.match(r'@("[^"]+"|[\w.$-]+) = (.*)', row)
            if not m or re.match(r"(internal|private) ", m[2]): continue
            (asks if re.match(r"(external|extern_weak|available_externally) ", m[2]) else has).add(m[1].strip('"'))
    plain = lambda n: n.removeprefix("\\01_").split("$")[0]    # how a Mac spells some, as in \01_realpath$DARWIN_EXTSN
    return {plain(n) for n in has}, {plain(n) for n in asks if not n.startswith("llvm.")}

def compile(job):
    system, flags, c = job
    r = subprocess.run([CLANG, *flags, "-Wno-everything", *(f"-Werror={w}" for w in WRONG), "-Wno-unknown-warning-option", "-O1", "-S", "-emit-llvm", "-o", "-", c], capture_output=True, text=True)
    return system, c, r.returncode, r.stderr, symbols(r.stdout)

def stage(root, to, packs):
    """a copy that Blood translates for others: it refuses C outside a package's folder there, so agents and cli bring game's along"""
    shutil.rmtree(to, ignore_errors=True); to.mkdir(parents=True); shutil.copy(root / "package.lock", to)
    shutil.copy(root / "package.blood", to)    # game.main is the program root even when phone and web depend on game
    names = [n for n in packs if n not in ("sdk", "island", "server")]
    for n in names: shutil.copytree(root / n, to / n, ignore=shutil.ignore_patterns(".blood", ".build", "win", "android", "ios"))
    (to / "workspace.blood").write_text(re.sub(r"members: .*", f"members: [{', '.join(chr(34) + n + chr(34) for n in names)}] }}", (root / "workspace.blood").read_text()))
    for n in names:
        for c in (to / n).glob("native/*.[ch]"):
            text = c.read_text(); new = text.replace('"../../game/native/', '"game/')
            if new == text: continue
            c.write_text(new); (to / n / "native/game").mkdir(exist_ok=True)
            for h in (root / "game/native").glob("*.[ch]"): shutil.copy(h, to / n / "native/game")

def translate(to, entry, system, triple, extern):
    """has Blood write a program for another system as LLVM's text, and looks where each name it asks for comes from"""
    out = to / "out" / f"{entry}-{triple}"
    r = subprocess.run(["blood", "build", entry, "--dev", "--target", triple, "--emit", "ir", "-o", out], cwd=to, capture_output=True, text=True)
    if r.returncode: return [f"For {system}: Blood can't translate {entry}\n" + "\n".join((r.stdout + r.stderr).strip().splitlines()[-25:])]
    has, asks = set(), set()
    for f in out.glob("*.ll"): h, a = symbols(f.read_text()); has |= h; asks |= a
    shutil.rmtree(out)
    if len(has) < 1000: return [f"For {system}: only {len(has)} names in {entry}, so this check no longer reads Blood's output rightly."]
    return [f"For {system}: {entry} asks for {n}, which neither our code nor that system's libraries have." for n in sorted(asks - has - extern)
        if not n.startswith(("blood_", "__blood", "__b2_")) and n != "__dso_handle"]    # Blood's own part and the linker have these

def main():
    global CLANG
    args = [a for a in sys.argv[1:] if a != "--blood"]; root = Path(args[0] if args else Path(__file__).parent.parent).resolve()
    CLANG = shutil.which(os.environ.get("CLANG", "clang")) or leave("clang isn't here, and only it compiles for other systems.")
    sdl = next((p for p in map(Path, ("/usr/include", "/usr/local/include", "/opt/homebrew/include")) if (p / "SDL3/SDL.h").exists()), None) or leave("SDL3's headers aren't here.")
    libc = headers(); short = lambda s: s.replace(f"{root}/", "")
    packs = {p.parent.name: package(p) for p in root.glob("*/package.blood")}
    def whole(name, seen): seen.add(name); [whole(d, seen) for d in packs[name][0] if d in packs and d not in seen]; return seen
    with tempfile.TemporaryDirectory() as t, concurrent.futures.ThreadPoolExecutor(8) as pool:
        t = Path(t)
        def put(at, text): at = t / at; at.parent.mkdir(parents=True, exist_ok=True); at.write_text(text)
        (t / "sdl").mkdir(); (t / "sdl/SDL3").symlink_to(sdl / "SDL3")
        for h in NOT_MICROSOFT: put(f"windows/{h}", f"#error Microsoft's compiler has no <{h}>\n")
        put("mac/sys/syscall.h", "int syscall(int, ...);\n"); put("mac/OpenGL/OpenGL.h", CGL)    # not among Apple's here
        put("phone/OpenGLES/ES3/gl.h", "#define GL_ES_VERSION_3_1 1\n#define GL_ES_VERSION_3_2 1\n#include <GLES3/gl32.h>\n"); put("phone/OpenGLES/ES3/glext.h", "#include <GLES2/gl2ext.h>\n")
        es = next((p for p in map(Path, ("/usr/include", "/usr/local/include")) if (p / "GLES3/gl32.h").exists()), None)
        if es: [(t / "phone" / d).symlink_to(es / d) for d in ("GLES2", "GLES3", "KHR")]
        use = lambda *dirs: [x for d in (*dirs, t / "sdl") for x in ("-isystem", str(d))]
        mac = ["-nostdlibinc", *use(t / "mac", libc / "include/any-darwin-any")]
        systems = {
            "Windows": (["game", "cli"], "windows", ["--target=x86_64-pc-windows-gnu", "-D_UCRT", "-D__USE_MINGW_ANSI_STDIO=0", "-D_SSIZE_T_DEFINED", "-D_PID_T_", "-D_MODE_T_", "-D_WIN32_WINNT=0x0A00", "-nostdlibinc", *use(t / "windows", libc / "include/any-windows-any")]),
            "the Mac": (["game", "cli"], "macos", ["--target=arm64-apple-macos11", *mac])}
        if es: systems["an iPhone"] = (["phone"], None, ["--target=arm64-apple-ios17.4", *use(t / "phone"), *mac])
        else: print("other_systems: not read as an iPhone would, since GLES3/gl32.h isn't here")
        ndk = os.environ.get("ANDROID_NDK_HOME"); roots = list(Path(ndk).glob("toolchains/llvm/prebuilt/*/sysroot")) if ndk else []
        if roots: systems["Android"] = (["phone"], None, ["--target=aarch64-linux-android28", f"--sysroot={roots[0]}", *use()])
        jobs, programs = {}, []
        for system, (tops, own, flags) in systems.items():
            for top in tops:
                parts = sorted(whole(top, set())); on = [packs[p][1][k] for p in parts for k in ("common", own) if k]
                files = [f for fs, _ in on for f in fs]; programs.append((system, top, files, {l for _, ls in on for l in ls}))
                for f in files: jobs[system, f] = (system, flags, f)
        done = {(s, c): (r, said, names) for s, c, r, said, names in pool.map(compile, jobs.values())}
        bad = []
        for (system, c), (r, said, _) in done.items():
            if r: bad.append(f"For {system}: {short(str(c))}\n" + short("\n".join(said.splitlines()[:12])))
        apple, gl, extern = mac_names(libc), mac_gl(mac), {}
        for system, top, files, libs in programs:
            if system == "Windows": known = dll_names(libc, sorted(libs - {"SDL3"} | {"kernel32", "ucrtbase", "vcruntime140"})) | IN_HEADERS
            elif system == "Android": known = {n for f in ("c", "m", "dl", "log", "android", "GLESv3") for n in elf_names(roots[0] / f"usr/lib/aarch64-linux-android/28/lib{f}.so")}
            else: known = apple | (gl | set(re.findall(r"\b(CGL\w+)\(", CGL)) if system == "the Mac" else set())
            if any(done[system, f][0] for f in files): continue    # what a broken file has isn't known
            has = {n for f in files for n in done[system, f][2][0]}; extern[system, top] = has | known
            for f in files:
                for n in sorted(done[system, f][2][1] - has - known):
                    if n.startswith("SDL_") or n.startswith("gl") and system == "an iPhone": continue    # their headers promise nothing they lack
                    bad.append(f"For {system}: {short(str(f))} asks for {n}, which neither our C nor the libraries {top}/package.blood names have.")
    if "--blood" in sys.argv and not bad:
        own = dll_names(libc, "kernel32 ntdll bcrypt ws2_32 api-ms-win-core-synch-l1-2-0".split())    # what Blood itself links there
        def both(system, triple, more):    # one after the other, since Blood drops a build when another starts on the same files
            to = root / ".build/other-systems" / triple; stage(root, to, packs)
            return [x for top in ("game", "cli") for x in translate(to, f"{top}.main", system, triple, extern[system, top] | more)]
        (root / ".build").mkdir(exist_ok=True)
        with open(root / ".build/other-systems.lock", "w") as lock, concurrent.futures.ThreadPoolExecutor() as pool:
            fcntl.flock(lock, fcntl.LOCK_EX)    # an earlier run that nobody waits for any more may still be at it
            for x in pool.map(both, ("Windows", "the Mac"), ("x86_64-pc-windows-msvc", "aarch64-apple-darwin"), (own, set())): bad += x
        if not bad: print("Windows, the Mac: Blood translates the game and bcraft, and every name has a home")
    bad = list(dict.fromkeys(bad))
    if len(jobs) < 60: bad.append(f"only {len(jobs)} files found to compile, so this check no longer reads package.blood rightly.")
    print("\n".join(bad) or f"{', '.join(systems)}: our C compiles and finds every name it asks for ({len(jobs)} files)"); return 1 if bad else 0

def elf_names(f): return [r.split()[-1].split("@")[0] for r in subprocess.run([shutil.which("llvm-nm") or "nm", "-D", "--defined-only", f], capture_output=True, text=True).stdout.splitlines()]

if __name__ == "__main__": sys.exit(main())
