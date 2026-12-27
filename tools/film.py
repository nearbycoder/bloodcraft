#!/usr/bin/env python3
"""Films of real play. A scene is a script for the scripted player (docs/PLAYTEST.md) with `reel NAME SECS` in it.

    tools/film.py SCENE.play [--size 1920,1080] [--tag NAME] [--draft] [game options]     plays it; films land in .build/films
                                                                                a draft is small and plain, six pictures a second
    tools/film.py --sheet FILM.mp4 [COUNT]                                      moments side by side, to judge it by
    tools/film.py --deliver FILM.mp4 OUTDIR NAME [--mb 2.5] [--still SECS]       mp4, webm and stills for a web page

The game waits for each picture, so a film is a perfect 60 a second however busy the machine is.
"""
import os, re, shutil, socket, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILMS = f"{ROOT}/.build/films"
sys.path.insert(0, f"{ROOT}/tools")
import play

QUIET = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]


def ports_free(n):
    held = [socket.create_server(("127.0.0.1", 0)) for _ in range(n)]
    ports = [s.getsockname()[1] for s in held]
    for s in held:
        s.close()
    return ports


def shoot(scene, size="1920,1080", tag="", extra=(), draft=False):
    name = os.path.splitext(os.path.basename(scene))[0] + (f"-{tag}" if tag else "")
    home = f"{ROOT}/.build/play/film-{name}"
    shutil.rmtree(home, ignore_errors=True)
    os.makedirs(f"{home}/shots")
    os.makedirs(FILMS, exist_ok=True)
    for d in ("sdk", "docs", "shaders", "skins", "audio"):
        os.symlink(f"{ROOT}/{d}", f"{home}/{d}")
    source = scene
    lines = open(scene).read().splitlines()
    # `wide: STEP` and `tall: STEP` are for a lying and for an upright picture.
    across, down = map(int, size.split(","))
    kind, other = ("wide: ", "tall: ") if across >= down else ("tall: ", "wide: ")
    if any(l.startswith((kind, other)) for l in lines):
        lines = [l.removeprefix(kind) for l in lines if not l.startswith(other)]
        scene = f"{home}/scene.play"
        open(scene, "w").write("\n".join(lines))
    rate = "60"
    if draft:
        rate, w, h = "6", *map(int, size.split(","))
        size = f"{w // 3 // 2 * 2},{h // 3 // 2 * 2}"
        lines = [re.sub(r"^(reel \S+ [\d.]+)$", r"\1 10", l) for l in lines]
        scene = f"{home}/draft.play"
        open(scene, "w").write("\n".join(lines))
        extra = [*extra, "--gfx", "medium"]
    for l in lines:  # what answers `@ivo ...` in this film, in place of an agent: a line for a shell
        if l.startswith("# companion:"):
            open(f"{home}/companion", "w").write(l[12:].strip() + "\n")
    for m in (w for l in lines if l.startswith("# plugins:") for w in l[10:].split()):  # and the plugins it wants
        one = f"{ROOT}/plugins/{m}"
        os.makedirs(f"{home}/plugins", exist_ok=True)
        shutil.copytree(one, f"{home}/plugins/{m}") if os.path.isdir(one) else shutil.copy(f"{one}.blood", f"{home}/plugins")
    for w in (w for l in lines if l.startswith("# files:") for w in l[8:].split()):  # `# files: MINE=plugins/its.blood`
        mine, its = w.split("=")
        os.makedirs(os.path.dirname(f"{home}/{its}"), exist_ok=True)
        shutil.copy(os.path.join(os.path.dirname(os.path.abspath(source)), mine), f"{home}/{its}")
    # Other games beside this one, as servers: `# partners: SCENE.play SCENE.play`. All play by one clock (`tempo`),
    # and $PORT1, $PORT2 in any of them are where the first and the second are found.
    partners = [w for l in lines if l.startswith("# partners:") for w in l[11:].split()]
    beside = []
    if partners:
        ports = ports_free(len(partners))
        swap = lambda text: re.sub(r"\$PORT(\d)", lambda m: str(ports[int(m[1]) - 1]), text)
        lines = swap("\n".join(lines)).splitlines()
        scene = f"{home}/here.play"
        open(scene, "w").write("\n".join(lines))
        open(f"{home}/tempo", "wb").write(bytes(8))
        for k, other in enumerate(partners):
            there = f"{home}/there{k + 1}"
            os.makedirs(f"{there}/shots")
            for d in ("sdk", "docs", "shaders", "skins", "audio"):
                os.symlink(f"{ROOT}/{d}", f"{there}/{d}")
            text = swap(open(os.path.join(os.path.dirname(os.path.abspath(source)), other)).read())
            open(f"{there}/scene.play", "w").write(text)
            his = [w for l in text.splitlines() if l.startswith("# options:") for w in l[10:].split()]
            around = {**os.environ, "BLOODCRAFT_HOME": there, "BLOODCRAFT_SOCKET": f"/tmp/bcfilm-{os.getpid()}-{k + 1}.sock", "BLOODCRAFT_TEMPO": f"{home}/tempo"}
            beside.append((around, subprocess.Popen(["nice", play.GAME, "--script", f"{there}/scene.play", "--fresh", "--size", "320,180", "--port", str(ports[k]), "--bind", "127.0.0.1", *his],
                                                    cwd=ROOT, env=around, preexec_fn=play.with_us)))
        # A gate that finds nobody at home stays shut, so the others get ready first: until they say `waypoint add ready`.
        end = time.time() + 180
        for around, game in beside:
            while "ready" not in subprocess.run([f"{ROOT}/.build/bcraft", "waypoint"], env=around, capture_output=True, text=True).stdout:
                if game.poll() is not None or time.time() > end:
                    sys.exit("another server of this scene never got ready")
                time.sleep(0.5)
    options = [w for l in lines if l.startswith("# options:") for w in l[10:].split()]
    reels = [l.split()[1] for l in lines if re.match(r"reel \S+ [\d.]+", l.strip())]
    crew = []
    for r in reels:
        pipe = f"{home}/shots/{r}.rgba"
        os.mkfifo(pipe)
        crew.append(subprocess.Popen(["nice", *QUIET, "-f", "rawvideo", "-pix_fmt", "rgba", "-s", size.replace(",", "x"), "-r", rate, "-i", pipe,
                                      "-vf", "vflip,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                                      "-c:v", "libx264", "-preset", "veryfast", "-crf", "10", f"{FILMS}/{name}-{r}.mp4"], preexec_fn=play.with_us))
    env = {**os.environ, "BLOODCRAFT_HOME": home, "BLOODCRAFT_SOCKET": f"/tmp/bcfilm-{os.getpid()}.sock"}
    if beside:
        env["BLOODCRAFT_TEMPO"] = f"{home}/tempo"
    else:
        options.append("--solo")
    done = subprocess.run(["nice", play.GAME, "--script", scene, "--fresh", "--size", size, *options, *extra], cwd=ROOT, env=env, preexec_fn=play.with_us)
    for p in crew:
        try:
            p.wait(20 if done.returncode == 0 else 2)
        except subprocess.TimeoutExpired:
            p.kill()
    for _, game in beside:
        game.terminate()
        game.wait()
    print("FILMED" if done.returncode == 0 else f"FAILED ({done.returncode})", *[f"{FILMS}/{name}-{r}.mp4" for r in reels])
    return done.returncode


def seconds(film):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", film]))


def sheet(film, count=12):
    out = film.replace(".mp4", "-sheet.jpg")
    across = 4 if count > 4 else count
    subprocess.check_call([*QUIET, "-i", film, "-vf", f"fps={count / seconds(film)},scale=480:-2,tile={across}x{-(-count // across)}", "-frames:v", "1", "-q:v", "3", out])
    print(out)


def deliver(film, folder, name, mb=2.5, still=0.0):
    """Two passes each, side by side, to a size and not a quality: a page has to load."""
    os.makedirs(folder, exist_ok=True)
    rate = int(mb * 8e6 / seconds(film) * 0.97)
    logs = f"{FILMS}/{name}"
    # The older format needs far more room for each picture, so it gets half as many.
    h264 = ["-vf", "fps=30", "-c:v", "libx264", "-preset", "slow", "-b:v", str(rate), "-maxrate", str(rate * 2), "-bufsize", str(rate * 3), "-pix_fmt", "yuv420p", "-an", "-passlogfile", logs]
    one = subprocess.Popen(["sh", "-c", 'n=$1; shift; "$@" -pass 1 -f null /dev/null && "$@" -pass 2 -movflags +faststart "$n"', "sh", f"{folder}/{name}.mp4", "nice", *QUIET, "-i", film, *h264])
    two = subprocess.Popen(["nice", *QUIET, "-i", film, "-c:v", "libsvtav1", "-preset", "5", "-b:v", str(int(rate * 0.7)), "-svtav1-params", "rc=1:tune=0", "-pix_fmt", "yuv420p10le", "-an", f"{folder}/{name}.webm"])
    for kind, how in (("webp", ["-c:v", "libwebp", "-quality", "86"]), ("avif", ["-c:v", "libsvtav1", "-crf", "26", "-pix_fmt", "yuv420p10le"]), ("png", [])):
        subprocess.check_call([*QUIET, "-ss", str(still), "-i", film, "-frames:v", "1", *how, f"{folder}/{name}.{kind}"])
    if one.wait() | two.wait():
        sys.exit("an encoder failed")
    for kind in ("mp4", "webm", "webp", "avif"):
        print(f"{folder}/{name}.{kind}  {os.path.getsize(f'{folder}/{name}.{kind}') / 1e6:.2f} MB")


def option(a, name, other):
    if name not in a:
        return other
    k = a.index(name)
    v = a[k + 1]
    del a[k:k + 2]
    return v


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "--sheet":
        sheet(a[1], int(a[2]) if len(a) > 2 else 12)
    elif a[0] == "--deliver":
        mb, still = float(option(a, "--mb", 2.5)), float(option(a, "--still", 0))
        deliver(a[1], a[2], a[3], mb, still)
    else:
        size, tag, draft = option(a, "--size", "1920,1080"), option(a, "--tag", ""), "--draft" in a
        a = [w for w in a if w != "--draft"]
        sys.exit(shoot(a[0], size, tag, a[1:], draft))
