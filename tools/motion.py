#!/usr/bin/env python3
"""tools/x motion [moves|hands|skins|watched] [NAMES] [--game FILE]: pictures of how people move, for looking at.

moves    a strip for every move: front, side and three quarters, eight moments each   exchange/motion/MOVE.png
hands    every hold and swing from inside, at 4:3, 16:9 and 21:9                      exchange/motion/hands-*.png
skins    every skin in skins/: from the front, walking away, and its own arm           exchange/motion/skins.png
watched  one player runs a course over real sockets while another watches, over a clean line and over
         one with 120 ms of delay between them, 40 ms of jitter and 3% of packets lost
                                                                                      exchange/motion/watched.mp4
NAMES is a comma list of moves or holds. No window is opened. The measurements are printed.
"""
import asyncio, os, random, shutil, socket, subprocess, sys, tempfile, threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "exchange", "motion")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Road:
    """A slow line to a port on this machine. TCP never loses anything: a lost packet is sent again
    after a round trip, and everything behind it waits. That is what is copied here."""

    def __init__(self, to, delay, jitter, loss, seed=5):
        self.to, self.delay, self.jitter, self.loss = to, delay, jitter, loss
        self.rng = random.Random(seed)
        self.port = free_port()
        self.up = threading.Event()
        threading.Thread(target=lambda: asyncio.run(self.serve()), daemon=True).start()
        self.up.wait()

    async def serve(self):
        async with await asyncio.start_server(self.meet, "127.0.0.1", self.port) as s:
            self.up.set()
            await s.serve_forever()

    async def meet(self, r, w):
        for _ in range(100):
            try:
                r2, w2 = await asyncio.open_connection("127.0.0.1", self.to)
                break
            except OSError:
                await asyncio.sleep(0.05)
        else:
            return w.close()
        for q in (w, w2):
            q.get_extra_info("socket").setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        await asyncio.gather(self.carry(r, w2), self.carry(r2, w))

    async def carry(self, r, w):
        loop, q = asyncio.get_running_loop(), asyncio.Queue()

        async def give():
            while True:
                due, b = await q.get()
                await asyncio.sleep(max(0, due - loop.time()))
                if not b:
                    break
                w.write(b)
            w.close()

        t, last = asyncio.create_task(give()), 0.0
        try:
            while True:
                b = await r.read(65536)
                due = loop.time() + self.delay + self.rng.random() * self.jitter
                if self.rng.random() < self.loss:
                    due += self.delay * 2 + 0.03
                last = max(due, last)
                q.put_nowait((last, b))
                if not b:
                    break
        except OSError:
            q.put_nowait((last, b""))
        try:
            await t
        except OSError:
            pass


def start(game, args, **kw):
    home = tempfile.mkdtemp(prefix="motion.", dir=os.path.join(ROOT, ".build"))
    env = dict(os.environ, BLOODCRAFT_HOME=home)
    p = subprocess.Popen(["nice", "-n", "5", game, *args], env=env, cwd=ROOT, **kw)
    p.home = home
    return p


def finish(ps, secs=80):
    bad = 0
    for p in ps:
        try:
            p.wait(secs)
        except subprocess.TimeoutExpired:
            p.kill()
            print("too slow, stopped:", " ".join(p.args[3:]))
        bad += p.returncode != 0
        shutil.rmtree(p.home, ignore_errors=True)
    return bad


def moves(game, only):
    src = open(os.path.join(ROOT, "game", "film.blood")).read().split("TAKES:")[1].split("\n]")[0]
    names = only.split(",") if only else [l.split('"')[1] for l in src.splitlines() if l.startswith('    ("')]
    return finish([start(game, ["--film", OUT, "--run", ",".join(names[i::3]), "--size", "1280,600"]) for i in range(min(3, len(names)))])


def hands(game, only):
    ps = []
    for name, size in (("4x3", "320,240"), ("16x9", "384,216"), ("21x9", "504,216")):
        ps.append(start(game, ["--film", f"{OUT}/hands-{name}.png", "--reel", "hands", "--size", size] + (["--run", only] if only else [])))
    return finish(ps)


def skins(game, only):
    return finish([start(game, ["--film", f"{OUT}/skins.png", "--reel", "skins", "--size", "1274,260"] + (["--run", only] if only else []))])


def watched(game, _):
    w, h, ps = 1280, 360, []
    for name, road in (("clean", None), ("rough", (0.060, 0.020, 0.03))):
        port = free_port()
        via = Road(port, *road).port if road else port
        log = open(os.path.join(ROOT, ".build", f"watched-{name}.log"), "w+")
        p = start(game, ["--film", "-", "--reel", "watched", "--port", str(port), "--run", str(via), "--size", f"{w},{h}"], stdout=subprocess.PIPE, stderr=log)
        text = "a clean line" if name == "clean" else "120 ms, 40 ms of jitter, 3% lost"
        f = f"drawtext=text='as they moved':x=14:y=12:fontsize=17:fontcolor=white:box=1:boxcolor=black@0.45:boxborderw=6,drawtext=text='as another saw them over {text.replace('%', chr(92) * 2 + '%').replace(',', chr(92) + ',')}':x={w // 2 + 14}:y=12:fontsize=17:fontcolor=white:box=1:boxcolor=black@0.45:boxborderw=6"
        p.enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", "-r", "30", "-i", "-", "-vf", f, "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p", f"{OUT}/watched-{name}.mp4"], stdin=p.stdout)
        p.stdout.close()
        p.log, p.name = log, name
        ps.append(p)
    bad = finish(ps, 150)
    for p in ps:
        bad += p.enc.wait() != 0
        p.log.seek(0)
        print(f"-- {p.name}\n{p.log.read()}", end="")
    if not bad:
        bad = subprocess.call(["ffmpeg", "-v", "error", "-y", "-i", f"{OUT}/watched-clean.mp4", "-i", f"{OUT}/watched-rough.mp4", "-filter_complex", "vstack", "-c:v", "libx264", "-crf", "33", "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", f"{OUT}/watched.mp4"])
    return bad


def main():
    a = sys.argv[1:]
    game = os.path.join(ROOT, "bloodcraft")
    if "--game" in a:
        i = a.index("--game")
        game = os.path.abspath(a[i + 1])
        del a[i : i + 2]
    todo = {"moves": moves, "hands": hands, "skins": skins, "watched": watched}
    if a and a[0] not in todo:
        print(__doc__)
        return 2
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.join(ROOT, ".build"), exist_ok=True)
    bad = sum(f(game, a[1] if len(a) > 1 else "") for k, f in todo.items() if not a or a[0] == k)
    print("pictures in", OUT)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
