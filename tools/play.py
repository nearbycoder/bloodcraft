#!/usr/bin/env python3
"""Plays Bloodcraft with no window, through the same keys and mouse a person uses.

    tools/play.py tests/play/first.play [--size 1280,720] [game options]   run a script, exit 1 if a step fails
    tools/play.py survival                                                 one of the plays at the bottom of this file

Pictures land in .build/play/NAME/shots. As a module, `Game` drives a game step by step and can look
at the world to decide what to do next. docs/PLAYTEST.md lists every step.
"""
import ctypes, math, os, shutil, signal, socket, struct, subprocess, sys, time, zlib
os.environ['BLOODCRAFT_ONLY_PATH'] = '1'    # never the real agent of whoever runs this: it is signed in and costs money

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.environ.get("BLOODCRAFT_GAME") or f"{ROOT}/.build/bloodcraft"    # another build, to compare two at once
AIRY = {"air", "water", "ichor"}


LIBC = ctypes.CDLL(None)


def with_us():
    """A game goes when the script that started it does, even one cut off by a time limit: left alone it would draw forever."""
    LIBC.prctl(1, signal.SIGKILL)    # PR_SET_PDEATHSIG


class Lost(Exception):
    pass


def patch(path, x0, y0, x1, y1):
    """How bright each pixel is, 0 to 255, in a part of a picture the game has saved."""
    d, i, z = open(path, "rb").read(), 8, b""
    while i < len(d):
        n, kind = struct.unpack(">I4s", d[i:i + 8])
        if kind == b"IHDR":
            wide, _high, deep, color = struct.unpack(">IIBB", d[i + 8:i + 18])
        if kind == b"IDAT":
            z += d[i + 8:i + 8 + n]
        i += 12 + n
    assert deep == 8 and color in (2, 6), "not one of the game's own pictures"
    b = {2: 3, 6: 4}[color]
    raw, size, out = zlib.decompress(z), wide * b, []
    up = bytearray(size)
    for y in range(y1):
        at = y * (size + 1)
        way, row = raw[at], bytearray(raw[at + 1:at + 1 + size])
        for k in range(size):
            if way == 0:
                break
            left, over, corner = (row[k - b], up[k], up[k - b]) if k >= b else (0, up[k], 0)
            if way == 4:
                p = left + over - corner
                da, db, dc = abs(p - left), abs(p - over), abs(p - corner)
                guess = left if da <= db and da <= dc else over if db <= dc else corner
            else:
                guess = (left, over, (left + over) // 2)[way - 1]
            row[k] = (row[k] + guess) & 255
        if y >= y0:
            out += [(row[k] * 2 + row[k + 1] * 5 + row[k + 2]) // 8 for k in range(x0 * b, x1 * b, b)]
        up = row
    return out


class Game:
    def __init__(self, name, *args, size="1280,720", fresh=True, keep=False, env=None, menu=False):
        self.name, self.home = name, f"{ROOT}/.build/play/{name}"
        if not keep:
            shutil.rmtree(self.home, ignore_errors=True)
        os.makedirs(f"{self.home}/plugins", exist_ok=True)
        for d in ("sdk", "docs", "shaders", "assets"):
            if not os.path.exists(f"{self.home}/{d}"):
                os.symlink(f"{ROOT}/{d}", f"{self.home}/{d}")
        self.sock = f"/tmp/bcqa-{os.getpid()}-{name}.sock"
        self.log = open(f"{self.home}/log", "ab")
        opts = [GAME, "--script", "-", "--size", size, *(["--menu"] if menu else ["--fresh"] if fresh else []), *args]
        if not menu and "--port" not in args and "--join" not in args:
            opts.append("--solo")
        self.p = subprocess.Popen(opts, cwd=ROOT, stdout=self.log, stderr=self.log, preexec_fn=with_us,
                                  env={**os.environ, "BLOODCRAFT_HOME": self.home, "BLOODCRAFT_SOCKET": self.sock, **(env or {})})
        for _ in range(1200):
            time.sleep(0.05)
            if self.p.poll() is not None:
                raise Lost(f"the game quit at once: {self.tail()}")
            try:
                if "--server" in args and self.cmd("who").startswith("ok"):
                    break
                if self.cmd("drive").startswith("ok") if menu else self.cmd("pos").startswith("ok") and self.cmd("who").strip() != "ok":
                    break
            except OSError:
                pass
        else:
            self.p.kill()    # nobody else would
            raise Lost("the game never answered (a game that joins another has no commands of its own: give it a script file)")
        self.failures = []

    def tail(self):
        return open(f"{self.home}/log").read()[-1500:]

    def cmd(self, *lines):
        """Commands from the console, for setting up and for looking around."""
        # Opening another world closes the socket and makes it again, so knock until someone answers.
        end = time.time() + (60 if hasattr(self, "failures") else 0)
        while True:
            s, out = socket.socket(socket.AF_UNIX), b""
            s.settimeout(60)
            try:
                s.connect(self.sock)
            except OSError:
                if time.time() >= end or self.p.poll() is not None:
                    raise
                time.sleep(0.1)
                continue
            try:
                s.sendall("\n".join(lines).encode())
                s.shutdown(socket.SHUT_WR)
                while b := s.recv(65536):
                    out += b
            except (ConnectionResetError, BrokenPipeError):
                # The game hangs up on whoever says nothing for a fifth of a second, which happens to us on a
                # busy machine. It read nothing then, so nothing was done and it can be said again.
                if out or time.time() >= end or self.p.poll() is not None:
                    raise
                time.sleep(0.1)
                continue
            except OSError:
                # Asking twice is harmless; doing twice is not.
                if time.time() >= end or lines[0] not in ("drive", "pos", "bag", "who"):
                    raise
                time.sleep(0.1)
                continue
            if out or time.time() >= end or lines[0] not in ("drive", "pos", "bag", "who"):
                break
            time.sleep(0.1)
        for l in out.decode().splitlines():
            if l.startswith("error"):
                print("   ! refused:", lines[0][:60], "->", l[:160], flush=True)
        return out.decode()

    def do(self, *steps, limit=90, strict=False):
        """Plays steps and waits for them. Returns False if one failed."""
        steps = [x.strip() for s in steps for x in s.split(";") if x.strip()]
        before = self.cmd("drive")
        n0 = int(before.split()[2]) if before.startswith("ok idle") else 0
        self.cmd(*[f"drive {s}" for s in steps])
        end = time.time() + limit
        while time.time() < end:
            r = self.cmd("drive")
            if r.startswith("ok idle"):
                bad = int(r.split()[2]) > n0
                if bad:
                    self.failures.append(r.strip())
                    print("   !", r.strip()[8:200], flush=True)
                    if strict:
                        raise Lost(r)
                return not bad
            time.sleep(0.02)
        self.cmd("drive stop")
        self.failures.append(f"timeout: {steps}")
        print("   ! timeout", steps[:3], flush=True)
        return False

    def shot(self, name):
        self.do(f"shot {name}")
        print(f"   picture {self.home}/shots/{name}.png", flush=True)

    def lively(self, name, x0, y0, x1, y1, secs=30):
        """Whether there is something to see in a part of the window: neither black nor all of one color."""
        end = time.time() + secs
        while True:
            self.do(f"shot {name}")
            q = sorted(patch(f"{self.home}/shots/{name}.png", x0, y0, x1, y1))
            low, middle, high = (q[len(q) * k // 100] for k in (5, 50, 95))
            if middle > 24 and high - low > 12:
                return True
            if time.time() > end:
                print(f"   ! {name}: brightness {low}, {middle}, {high} of 255 at {x0},{y0} to {x1},{y1}", flush=True)
                return False
            time.sleep(0.3)

    def stats(self):
        return dict(w.split("=", 1) for w in self.cmd("pos").split() if "=" in w)

    def pos(self):
        s = self.stats()
        return int(s["x"]), int(s["y"]), int(s["z"])

    def scan(self, r=12, up=8, down=4):
        """Every block near the player: {(x, y, z): name}."""
        x, y, z = self.pos()
        at = [(x + i, y + j, z + k) for j in range(-down, up + 1) for i in range(-r, r + 1) for k in range(-r, r + 1)]
        got = {}
        for i in range(0, len(at), 4000):
            part = at[i:i + 4000]
            for p, l in zip(part, self.cmd(*[f"get {a} {b} {c}" for a, b, c in part]).splitlines()):
                got[p] = l[3:]
        return got

    def near(self, want, r=12, up=8, down=4, world=None):
        """Blocks whose name passes `want`, nearest first."""
        x, y, z = self.pos()
        w = world or self.scan(r, up, down)
        ok = want if callable(want) else (lambda n: n == want)
        return sorted((p for p, n in w.items() if ok(n)), key=lambda p: math.dist(p, (x, y + 1, z)))

    def quit(self):
        try:
            self.cmd("drive quit")
        except OSError:
            pass
        try:
            code = self.p.wait(20)
        except subprocess.TimeoutExpired:
            self.p.kill()
            code = "hung"
        if code not in (0, 1):
            print("   ! the game ended with", code, self.tail(), flush=True)
            self.failures.append(f"exit {code}")
        return code

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.quit()


def paint(path, r, g, b, a=255, size=16):
    """A small picture, checkered a little so it isn't one flat color."""
    rows = b"".join(b"\0" + b"".join(bytes([max(0, c - (x + y) % 2 * 12) for c in (r, g, b)] + [a]) for x in range(size)) for y in range(size))
    part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b""))


def run_file(path, extra):
    name = os.path.splitext(os.path.basename(path))[0]
    home = f"{ROOT}/.build/play/{name}"
    shutil.rmtree(home, ignore_errors=True)
    os.makedirs(home)
    os.symlink(f"{ROOT}/shaders", f"{home}/shaders")
    with open(path) as f:  # a play can name its own game options on a line starting "# options:"
        lines = f.readlines()
    extra = [w for line in lines if line.startswith("# options:") for w in line[10:].split()] + extra
    for line in lines:  # "# pack NAME PICTURE R G B [A]" makes a tiny texture pack to try, a picture a line
        if line.startswith("# pack "):
            pack, pic, *color = line[7:].split()
            paint(f"{home}/packs/{pack}/assets/minecraft/textures/{pic}.png", *map(int, color))
        if line.startswith("# file "):  # "# file PACK PATH FROM" copies one of the repo's own test files into it
            pack, to, source = line[7:].split()
            to = f"{home}/packs/{pack}/assets/minecraft/{to}"
            os.makedirs(os.path.dirname(to), exist_ok=True)
            shutil.copy(f"{ROOT}/{source}", to)
        if line.startswith("# rule "):  # "# rule NAME FILE KEY=VALUE..." says how its pictures join
            pack, name, *says = line[7:].split()
            note = f"{home}/packs/{pack}/assets/minecraft/optifine/ctm/{name}.properties"
            os.makedirs(os.path.dirname(note), exist_ok=True)
            with open(note, "w") as f:
                f.write("\n".join(says))
    mods = [w for l in lines if l.startswith("# plugins:") for w in l[10:].split()]
    if mods:  # and the plugins it wants, on a line starting "# plugins:"
        os.makedirs(f"{home}/plugins")
        for d in ("sdk", "docs"):
            os.symlink(f"{ROOT}/{d}", f"{home}/{d}")
        for m in mods:
            one = f"{ROOT}/plugins/{m}"
            shutil.copytree(one, f"{home}/plugins/{m}") if os.path.isdir(one) else shutil.copy(f"{one}.blood", f"{home}/plugins")
    args = [GAME, "--script", path]
    if "--menu" not in extra:
        args.append("--fresh")
    if "--size" not in extra:
        args += ["--size", "1280,720"]
    if "--port" not in extra and "--join" not in extra and "--menu" not in extra:
        args.append("--solo")
    more = dict(w.split("=", 1) for l in lines if l.startswith("# env:") for w in l[6:].split())
    if "--shown" in extra:  # everything as players have it, window and all, but on a screen that isn't there
        more |= {"SDL_VIDEODRIVER": "offscreen", "SDL_AUDIODRIVER": "dummy", "DISPLAY": "", "WAYLAND_DISPLAY": ""}
    p = subprocess.Popen(args + extra, env={**os.environ, **more, "BLOODCRAFT_HOME": home, "BLOODCRAFT_SOCKET": f"/tmp/bcqa-{os.getpid()}.sock"},
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", preexec_fn=with_us)
    # A shader that doesn't compile leaves something undrawn, and the script would never notice.
    undrawn = False
    for line in p.stdout:
        print(line, end="", flush=True)
        undrawn |= line.startswith(("shader:", "link:", "refused:"))
    code = p.wait() or (1 if undrawn else 0)
    print("PLAYED" if code == 0 else f"FAILED ({'OpenGL complained' if undrawn else code})", path)
    return code


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    if os.path.exists(sys.argv[1]):
        sys.exit(run_file(sys.argv[1], sys.argv[2:]))
    sys.path.insert(0, f"{ROOT}/tests/play")
    import plays
    sys.exit(plays.main(sys.argv[1:]))
