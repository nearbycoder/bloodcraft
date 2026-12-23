#!/usr/bin/env python3
"""A server with thousands of blocks, each with a picture of its own: someone joins late, blocks change and arrive
while they look, the server restarts from its save, and they come back to the same wall.

    python3 tools/many_test.py [HOW_MANY] [PORT] [GAME OPTIONS...]    exit 1 if a step fails; pictures land in .build/many25731/ann/shots
"""
import colorsys, os, shutil, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 25731
HOME, GAME, TOOL = f"{ROOT}/.build/many{PORT}", f"{ROOT}/.build/bloodcraft", f"{ROOT}/.build/bcraft"
MANY = int(sys.argv[1]) if len(sys.argv) > 1 else 6000
W, H = 50, 30
running = []
BEGAN = time.time()


def env(who):
    os.makedirs(f"{HOME}/{who}", exist_ok=True)
    return {**os.environ, "BLOODCRAFT_HOME": f"{HOME}/{who}", "BLOODCRAFT_SOCKET": f"/tmp/bcmany-{os.getpid()}-{who}"}


def start(who, *args):
    p = subprocess.Popen([GAME, *args], cwd=ROOT, env=env(who), stdout=open(f"{HOME}/{who}/log", "a"), stderr=subprocess.STDOUT)
    running.append(p)
    return p


def ask(who, line):
    r = subprocess.run([TOOL, *line.split()], env=env(who), capture_output=True, text=True, timeout=60)
    return (r.stdout + r.stderr).strip()


def tell(who, lines):
    """Many commands down one line. Any that fails ends the test."""
    began = time.time()
    r = subprocess.run([TOOL, "-"], input="\n".join(lines) + "\n", env=env(who), capture_output=True, text=True, timeout=90)
    bad = [l for l in (r.stdout + r.stderr).splitlines() if "error" in l]
    check(not bad, f"{len(lines)} commands in {time.time() - began:.1f} s {bad[:2]}")


def until(what, why, secs=60):
    end = time.time() + secs
    while time.time() < end:
        if r := what():
            return r
        time.sleep(0.1)
    check(False, f"{why} within {secs} s; see {HOME}/*/log")


def check(good, what):
    print("ok  " if good else "FAIL", f"{time.time() - BEGAN:5.1f} s ", what, flush=True)
    if not good:
        sys.exit(1)


def color(i, turn=0.0):
    x, y = i % W, i // W % H
    return "".join(f"{int(c * 255):02x}" for c in colorsys.hsv_to_rgb((x / W + turn) % 1, 1 - .7 * y / H, 1))


def serve(*more):
    p = start("s", "--server", "--creative", "--seed", "41", "--world", "many", "--bind", "127.0.0.1", "--port", str(PORT), *more)
    until(lambda: ask("s", "rule").startswith("ok"), "the server answers")
    return p


SCRIPT = """
until 60 see look at this
wait 3
shot joined
until 60 see and now this
wait 3
shot changed
"""
AGAIN = """
until 60 see here again
wait 3
shot again
"""


def play(script):
    open(f"{HOME}/ann.play", "w").write(script)
    return start("ann", "--script", f"{HOME}/ann.play", "--join", f"127.0.0.1:{PORT}", "--name", "ann", "--radius", "4", "--size", "960,540", *sys.argv[3:])


def main():
    shutil.rmtree(HOME, ignore_errors=True)
    server = serve("--fresh")
    tell("s", [f"defblock z{i} base={color(i)}" for i in range(MANY)])
    wall = range(MANY - W * H, MANY)
    place = lambda i: (i % W - W // 2, 88 + i // W % H, -28)
    tell("s", ["time 0.3", "fill -4 99 -3 4 99 3 bonestone"] + ["set %d %d %d z%d" % (*place(i), i) for i in wall])
    began = time.time()
    ann = play(SCRIPT)
    until(lambda: "ann" in ask("s", "who"), "ann is in")
    print(f"     a late joiner was in after {time.time() - began:.1f} s", flush=True)
    stand = lambda: ask("s", "as ann tp 0.5 100.1 0.5 0 0")
    stand()
    def shot(name):
        until(lambda: os.path.exists(f"{HOME}/ann/shots/{name}.png") or ann.poll() is not None, f"picture {name}")
        check(ann.poll() in (None, 0), f"ann took a picture: {name}")
    ask("s", "say look at this")
    shot("joined")
    # Every tenth block turns another color, and new ones take the place of a column.
    tell("s", [f"defblock z{i} base={color(i, .5)}" for i in wall if i % 10 == 0] + [f"defblock late{k} base=ffffff glow=9" for k in range(H)]
         + ["set 0 %d -28 late%d" % (88 + k, k) for k in range(H)])
    ask("s", "say and now this")
    shot("changed")
    names = lambda: [ask("s", "get %d %d %d" % place(i)) for i in list(wall)[::97]]
    was = names()
    check(all(f"z{i}" in w or "late" in w for i, w in zip(list(wall)[::97], was)), f"the wall is as built: {was[:2]}")
    check(ann.wait(30) == 0, "ann saw it all")
    server.terminate()
    server.wait(30)
    server = serve()
    check(names() == was, "and after a restart it still is")
    ann = play(AGAIN)
    until(lambda: "ann" in ask("s", "who"), "ann is back")
    stand()
    ask("s", "say here again")
    shot("again")


try:
    main()
finally:
    for p in running:
        if p.poll() is None:
            p.kill()
            p.wait()
