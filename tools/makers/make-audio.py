#!/usr/bin/env python3
"""Makes music with ACE-Step 1.5 and sounds with MOSS-SoundEffect 2 for Bloodcraft. Setup: docs/MUSIC.md.

    make-audio.py REQUEST.json      carries out one request (this is what the game runs)
    make-audio.py --check           says what is there, where, and what is missing
    make-audio.py --setup           looks for models that are here already, lists what would be downloaded and how big it is,
                                    asks, then does it

Models that are here already can stay where they are. Name their folder in $BLOODCRAFT_MODELS, or in a file `models` in the
game's folder, one folder to a line. The Hugging Face cache and ComfyUI are looked through as well. All of these are only read,
never changed. What --setup downloads goes into a folder of its own, ~/.local/share/bloodcraft-models unless you say otherwise.
Nothing is downloaded by a request, ever.
It uses the processor. BLOODCRAFT_MUSIC_ON_CHIP=yes lets songs use the graphics chip: faster, but it can freeze the picture.
Its last line of output is what the game tells the player when something fails."""
import glob, json, os, shutil, subprocess, sys, time

SCRIPT = os.path.abspath(__file__)
GAME = os.environ.get("BLOODCRAFT_HOME") or os.path.dirname(os.path.dirname(os.path.dirname(SCRIPT)))
OWN = os.path.expanduser("~/.local/share/bloodcraft-models")
THREADS = max(1, min(6, (os.cpu_count() or 4) // 4))
MUSIC_MODEL = os.environ.get("BLOODCRAFT_MUSIC_MODEL", "acestep-v15-turbo")
MOSS_WEIGHTS = "OpenMOSS-Team/MOSS-SoundEffect-v2.0"
# What a song needs, each a folder with weights in it; and what a folder with the sound model looks like.
MUSIC_PARTS = [MUSIC_MODEL, "vae", "Qwen3-Embedding-0.6B"]
SOUND_PARTS = ["transformer", "text_encoder", "vae"]
CHIP = os.environ.get("BLOODCRAFT_MUSIC_ON_CHIP") == "yes"
FEEL = {"day": "calm exploration", "dusk": "wistful evening", "night": "still, lonely night", "cave": "dark caves, echoing", "under": "underworld, low and majestic", "danger": "tense, being hunted, driving rhythm",
        "red": "ominous ritual, dread", "build": "light, playful, making things", "boss": "battle with a giant, huge drums", "title": "main theme, wonder", "storm": "storm, restless", "ice": "frozen and vast, crystalline",
        "far": "alien and strange", "train": "rolling train rhythm, hopeful"}


def fail(why):
    print(why, flush=True)
    sys.exit(1)


def named():
    """Folders the player named."""
    out = [f for f in os.environ.get("BLOODCRAFT_MODELS", "").split(os.pathsep) if f.strip()]
    try:
        out += [l.strip() for l in open(os.path.join(GAME, "models")) if l.strip() and not l.strip().startswith("#")]
    except OSError:
        pass
    return [os.path.abspath(os.path.expanduser(f.strip())) for f in out]


def comfy():
    return [f for f in map(os.path.expanduser, ("~/ComfyUI", "~/comfy/ComfyUI", "~/Documents/ComfyUI", "~/.local/share/ComfyUI", "/opt/ComfyUI")) if os.path.isdir(f)]


def places():
    """Every folder weights could be in, the player's own choice first."""
    hub = os.environ.get("HF_HUB_CACHE") or os.path.join(os.environ.get("HF_HOME") or os.path.expanduser("~/.cache/huggingface"), "hub")
    out = []
    for f in named() + [OWN]:
        out += [f, *(os.path.join(f, k) for k in ("checkpoints", "ace/checkpoints", "ACE-Step-1.5/checkpoints", "moss-weights"))]
        out += sorted(glob.glob(os.path.join(glob.escape(f), "models--*", "snapshots", "*")))
    for org in ("models--ACE-Step--*", "models--OpenMOSS-Team--MOSS-SoundEffect*"):
        out += sorted(glob.glob(os.path.join(glob.escape(hub), org, "snapshots", "*")))
    for c in comfy():
        out += [os.path.join(c, "models")] + sorted(glob.glob(os.path.join(glob.escape(c), "models", "*", ""))) + sorted(glob.glob(os.path.join(glob.escape(c), "models", "*", "*", "")))
    return [f for f in dict.fromkeys(os.path.normpath(f) for f in out) if os.path.isdir(f)]


def weights(folder):
    """Whether a folder holds weights that are really there: a download that broke off leaves links to nothing."""
    f = [w for k in ("*.safetensors", "*.pth", "*.bin") for w in glob.glob(os.path.join(glob.escape(folder), k))]
    return bool(f) and all(os.path.exists(w) for w in f)


def find(kind):
    """Where everything is: {part: folder}. What isn't there isn't in it."""
    got = {}
    all_ = places()
    for p in MUSIC_PARTS if kind == "music" else ():
        for f in all_:
            # Many models have a part named `vae`. It is the right one beside an ACE-Step model, or where --setup put it.
            if not f.startswith(OWN) and not glob.glob(os.path.join(glob.escape(f), "acestep-*")):
                continue
            if weights(os.path.join(f, p)) and os.path.exists(os.path.join(f, p, "config.json")):
                got[p] = os.path.join(f, p)
                break
    for f in all_ if kind == "sound" else ():
        if os.path.exists(os.path.join(f, "model_index.json")) and all(weights(os.path.join(f, p)) for p in SOUND_PARTS):
            got["weights"] = f
            break
    code, mark, env = ("ace", "acestep/handler.py", "va") if kind == "music" else ("moss", "moss_soundeffect_v2/__init__.py", "vm")
    for f in named() + [OWN]:
        for c in (os.path.join(f, code), f):
            if "code" not in got and os.path.exists(os.path.join(c, mark)):
                got["code"] = c
        if "python" not in got and os.path.exists(os.path.join(f, env, "bin/python")):
            got["python"] = os.path.join(f, env, "bin/python")
    return got


def lacks(kind):
    got = find(kind)
    return [p for p in ("code", "python", *(MUSIC_PARTS if kind == "music" else ["weights"])) if p not in got]


def missing(kind):
    no = lacks(kind)
    return f"the {kind} model is not all here, {', '.join(no)} missing; run make-audio.py --setup" if no else ""


def free_gb():
    """Memory that is really free: the computer's, and for a song on the graphics chip also its share of it."""
    free = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo")}["MemAvailable"] / 1e6
    for card in glob.glob("/sys/class/drm/card*/device") if CHIP else ():
        try:
            total, used = (int(open(f"{card}/mem_info_gtt_{k}").read()) for k in ("total", "used"))
            free = min(free, (total - used) / 1e9)
        except OSError:
            pass
    return free


def shelf(got, work):
    """A folder of our own for ACE-Step to load from. It copies its newest code beside the weights each time, and that must not
    happen in anybody else's folder: so big files are links and small ones copies."""
    top = os.path.join(work, "models")
    shutil.rmtree(top, ignore_errors=True)
    for p in MUSIC_PARTS:
        for at, _dirs, files in os.walk(got[p]):
            to = os.path.join(top, p, os.path.relpath(at, got[p]))
            os.makedirs(to, exist_ok=True)
            for f in files:
                src = os.path.join(at, f)
                if os.path.getsize(src) > 1000000:
                    os.symlink(os.path.realpath(src), os.path.join(to, f))
                else:
                    shutil.copyfile(src, os.path.join(to, f))
    return top


def music(q):
    got, work = find("music"), os.path.dirname(os.path.abspath(q["out"]))
    sys.path.insert(0, got["code"])
    os.environ.update(ACESTEP_CHECKPOINTS_DIR=shelf(got, work), HF_MODULES_CACHE=os.path.join(work, "modules"))
    os.environ.update(ACESTEP_GENERATION_TIMEOUT="5400", ACESTEP_LM_BACKEND="pt",   # its own limit of ten minutes is meant for graphics chips
                      TOKENIZERS_PARALLELISM="false", PYTORCH_ALLOC_CONF="expandable_segments:True", MIOPEN_FIND_MODE="FAST", HF_HUB_OFFLINE="1")
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    import torch
    # The graphics chip is many times faster, but while a game draws on the same chip a song has hung it, and the driver
    # then restarts it for every program on the computer. So it is only used where the player says so.
    device = "cuda" if CHIP and torch.cuda.is_available() else "cpu"
    torch.set_num_threads(THREADS)
    model = AceStepHandler()
    # All it needs has been found by now. Left to itself it would download a language model that isn't used here.
    model._ensure_models_present = lambda *_, **__: None
    model._progress_estimates_path = os.path.join(work, "progress.json")
    print(model.initialize_service(project_root=got["code"], config_path=MUSIC_MODEL, device=device, offload_to_cpu=device != "cpu", offload_dit_to_cpu=device != "cpu")[1], flush=True)
    if device == "cpu":
        # Its short windows, meant for chips with little memory, turn every moment into sound twice.
        model._get_auto_decode_chunk_size = lambda *_: 768
    flags = open("/proc/cpuinfo").read() if os.path.exists("/proc/cpuinfo") else ""
    if device == "cpu" and ("avx512_bf16" in flags or "amx_bf16" in flags):
        # These processors multiply 16-bit numbers many times faster than the 32-bit ones the model falls back to.
        model.dtype = torch.bfloat16
        for part in (model.model, model.text_encoder):
            part.to(model.dtype)
        model.silence_latent = model.silence_latent.to(model.dtype)
    words = ", ".join(filter(None, [q["prompt"], FEEL.get(q["mood"], ""), "steady seamless loop" if q["loops"] else "spacious, gentle dynamics", "instrumental, no vocals, high quality studio recording"]))
    turbo = "turbo" in MUSIC_MODEL
    p = GenerationParams(task_type="text2music", caption=words[:500], lyrics="[Instrumental]", instrumental=True, duration=q["seconds"], seed=q["seed"], inference_steps=8 if turbo else 50, guidance_scale=7.0, shift=3.0 if turbo else 1.0, thinking=False)
    r = generate_music(model, None, p, GenerationConfig(batch_size=1, use_random_seed=False, seeds=[q["seed"]], audio_format="flac"), save_dir=os.path.join(work, "raw"))
    if not r.success:
        fail("the music model stopped: " + str(r.error).strip().splitlines()[-1][:150])
    return r.audios[0]["path"]


def sound(q):
    got = find("sound")
    sys.path.insert(0, got["code"])
    os.environ.update(TORCHDYNAMO_DISABLE="1", HF_HUB_OFFLINE="1")
    import torch
    torch.set_num_threads(THREADS)
    # On the processor on purpose: on some graphics chips this model hangs the whole desktop.
    from moss_soundeffect_v2 import MossSoundEffectPipeline
    import soundfile
    pipe = MossSoundEffectPipeline.from_pretrained(got["weights"], torch_dtype=torch.bfloat16, device="cpu")
    # It always makes a whole window and cuts it to length. Its own window is 30 seconds, most of it thrown away.
    secs = max(2, q["seconds"])
    a = pipe(prompt=q["prompt"], seconds=secs, num_inference_steps=25, cfg_scale=4.0, max_inference_seconds=max(10, secs), seed=q["seed"] % 2**31)
    w = torch.as_tensor(a).detach().float().cpu().squeeze()
    w = w[None] if w.ndim == 1 else w
    f = q["out"] + ".wav"
    soundfile.write(f, w.numpy().T, 48000)
    return f


def finish(src, q):
    """Trims silence, evens out loudness, and writes what the game reads."""
    import numpy as np
    import soundfile
    x, rate = soundfile.read(src, dtype="float32", always_2d=True)
    x = x[:, :2]
    if q["kind"] == "sound":
        x = x.mean(1, keepdims=True)
    loud = np.abs(x).max(1)
    on = np.where(loud > loud.max() * 0.01)[0]
    if loud.max() < 1e-4 or not len(on):
        fail("what came out was silence; try other words")
    x = x[max(0, on[0] - 100):on[-1] + 1]
    # The music model sometimes stops dead, waits, and adds a scrap. Nothing after a long silence near the end belongs to the piece.
    step = rate // 10
    peaks = np.abs(x[:len(x) // step * step]).max(1).reshape(-1, step).max(1)
    run = 0
    for i in range(int(len(peaks) * 0.6), len(peaks)) if q["kind"] == "music" else ():
        run = run + 1 if peaks[i] < peaks.max() * 0.01 else 0
        if run >= 12:
            x = x[:(i - 11) * step]
            break
    n = min(len(x) // 4, int(rate * (1.5 if q["kind"] == "music" else 0.4)))
    if q["loops"] and n > 0:
        # Its end is laid over its beginning, so it goes round without a jump.
        t = np.linspace(0, np.pi / 2, n)[:, None]
        x[:n] = x[:n] * np.sin(t) + x[-n:] * np.cos(t)
        x = x[:-n].copy()
    else:
        n = min(len(x) // 2, int(rate * (3 if q["kind"] == "music" else 0.05)))
        x[-n:] *= np.cos(np.linspace(0, np.pi / 2, n))[:, None] ** 2
    level = float(np.sqrt((x ** 2).mean()))
    x *= min(0.09 / level if q["kind"] == "music" else 99.0, 0.89 / np.abs(x).max())
    part = q["out"] + ".part"
    with soundfile.SoundFile(part, "w", rate, x.shape[1], format="OGG", subtype="VORBIS") as f:
        for i in range(0, len(x), 65536):   # in pieces: writing long Vorbis files in one go has crashed libsndfile
            f.write(x[i:i + 65536])
    os.replace(part, q["out"])
    os.remove(src)


def box(got):
    """Where bwrap is installed, the folders with the models can't be written to at all, and there is no graphics chip to find."""
    b = shutil.which("bwrap")
    if not b:
        return []
    cmd = [b, "--dev-bind", "/", "/"] + ([] if CHIP else ["--dev", "/dev", "--tmpfs", "/dev/shm"])
    for f in dict.fromkeys(os.path.dirname(os.path.dirname(f)) if k == "python" else f for k, f in got.items()):
        # The Hugging Face cache keeps the real files beside `snapshots`, with links to them inside.
        f = f.split(os.sep + "snapshots" + os.sep)[0]
        cmd += ["--ro-bind", f, f]
    cmd += ["--die-with-parent"]
    return cmd if subprocess.run(cmd + ["true"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0 else []


def request(path):
    q = json.load(open(path))
    kind = q["kind"]
    # Only processor time nobody else wants. The game starts this with `nice`, but some systems set that back by program name.
    if hasattr(os, "SCHED_IDLE"):
        os.sched_setscheduler(0, os.SCHED_IDLE, os.sched_param(0))
    if not CHIP:
        os.environ.update(HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1")
    if kind not in ("music", "sound"):
        fail("this script makes music and sounds, nothing else")
    why = missing(kind)
    if why:
        fail(why)
    got = find(kind)
    if not os.environ.get("BLOODCRAFT_MAKER_INSIDE"):
        # Python would leave compiled files beside other people's code. And threads with nothing to do should sleep instead
        # of turning in circles, which on a busy computer costs most of the time.
        os.environ.update(BLOODCRAFT_MAKER_INSIDE="1", PYTHONDONTWRITEBYTECODE="1", OMP_WAIT_POLICY="PASSIVE", GOMP_SPINCOUNT="0", OMP_NUM_THREADS=str(THREADS), MKL_NUM_THREADS=str(THREADS))
        cmd = [got["python"], SCRIPT, os.path.abspath(path)]
        os.execv((box(got) + cmd)[0], box(got) + cmd)
    need = 12 if kind == "music" else 10
    if free_gb() < need:
        fail(f"only {free_gb():.0f} GB of memory is free and the {kind} model wants {need}")
    finish(music(q) if kind == "music" else sound(q), q)
    print("done", flush=True)


SIZES = {"music": {"code": 0.1, "python": 15, MUSIC_MODEL: 4.8, "vae": 0.4, "Qwen3-Embedding-0.6B": 1.2}, "sound": {"code": 0.1, "python": 16, "weights": 11.5}}


def report():
    for kind in SIZES:
        got = find(kind)
        print(f"{kind}: {'ready' if not lacks(kind) else 'not ready'}")
        for p in SIZES[kind]:
            print(f"  {p}: {got.get(p, 'missing')}")
    for c in comfy():
        for f in glob.glob(os.path.join(glob.escape(c), "models", "**", "*ace*step*.safetensors"), recursive=True):
            if not os.path.exists(os.path.join(os.path.dirname(f), "config.json")):
                print(f"{f} is packed for ComfyUI, which this script can't read. It is left alone.")


def setup():
    if not named():
        f = input("A folder with models that are here already (empty for none; it is only read): ").strip()
        if f:
            os.environ["BLOODCRAFT_MODELS"] = os.path.abspath(os.path.expanduser(f))
    report()
    todo = {k: lacks(k) for k in SIZES}
    line = f"python3 {SCRIPT}"
    if os.environ.get("BLOODCRAFT_MODELS"):
        line = f"BLOODCRAFT_MODELS='{os.environ['BLOODCRAFT_MODELS']}' {line}"
    ready = f"Ready. Put this line in the file `maker` in the game's folder:\n  {line}"
    if not any(todo.values()):
        print(ready)
        return
    lab = OWN
    os.makedirs(os.path.dirname(lab), exist_ok=True)
    print(f"""
Missing, and to be downloaded into {lab}:
  for music, ACE-Step 1.5 (MIT licence): {', '.join(todo['music']) or 'nothing'}
  for sounds, MOSS-SoundEffect 2 (Apache-2.0): {', '.join(todo['sound']) or 'nothing'}
About {sum(SIZES[k][p] for k in todo for p in todo[k]):.0f} GB; {shutil.disk_usage(os.path.dirname(lab)).free / 1e9:.0f} GB is free there. It needs git and uv (https://docs.astral.sh/uv).
It comes from github.com, huggingface.co and pytorch.org. Nothing else is sent anywhere.""")
    for tool in ("git", "uv"):
        if not shutil.which(tool):
            fail(f"{tool} is not installed")
    index = "cpu"
    if "python" in todo["music"] + todo["sound"]:
        index = {"amd": "rocm7.2", "nvidia": "cu128", "none": "cpu"}.get(input("Which graphics chip: amd, nvidia or none? ").strip().lower()) or fail("amd, nvidia or none")
    if input("Download that now? Type yes: ").strip() != "yes":
        fail("Nothing was downloaded.")
    os.makedirs(lab, exist_ok=True)

    def run(*a):
        print("+", " ".join(a), flush=True)
        subprocess.run(a, check=True, cwd=lab)
    for kind, code, where, env in (("music", "ace", "https://github.com/ace-step/ACE-Step-1.5.git", "va"), ("sound", "moss", "https://github.com/OpenMOSS/MOSS-TTS.git", "vm")):
        if "code" in todo[kind]:
            run("git", "clone", "--depth", "1", where, code)
        if "python" in todo[kind]:
            run("uv", "venv", "--python", "3.12", env)
            run("uv", "pip", "install", "--python", f"{env}/bin/python", "torch==2.11.0", "torchaudio==2.11.0", "torchvision", "--index-url", f"https://download.pytorch.org/whl/{index}")
            if kind == "music":
                want = [l for l in open(os.path.join(find(kind)["code"], "requirements.txt")).read().splitlines() if l.strip() and not l.startswith(("#", "-", "torch")) and not any(w in l for w in ("gradio", "tensorboard", "lightning"))]
                open(os.path.join(lab, "want.txt"), "w").write("\n".join(want + ["pytorch-wavelets>=1.3.0", "pywavelets", "setuptools<72", "soundfile", "huggingface_hub"]) + "\n")
                run("uv", "pip", "install", "--python", "va/bin/python", "-r", "want.txt")
            else:
                run("uv", "pip", "install", "--python", "vm/bin/python", "numpy==1.26.4", "einops", "pillow", "tqdm", "safetensors", "transformers==4.57.1", "diffusers==0.37.1", "ftfy", "regex", "soundfile", "imageio", "descript-audiotools==0.7.2", "huggingface_hub", "modelscope", "pandas", "accelerate", "peft")
    hf = os.path.join(os.path.dirname(find("music")["python"]), "hf")
    parts = [p for p in todo["music"] if p in MUSIC_PARTS]
    if parts:
        run(hf, "download", "ACE-Step/Ace-Step1.5", *(w for p in parts for w in ("--include", f"{p}/*")), "--local-dir", os.path.join(lab, "checkpoints"))
    if "weights" in todo["sound"]:
        run(hf, "download", MOSS_WEIGHTS, "--local-dir", os.path.join(lab, "moss-weights"))
    still = {k: v for k in SIZES if (v := lacks(k))}
    print(f"Still missing: {still}" if still else ready)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
    elif sys.argv[1] == "--setup":
        setup()
    elif sys.argv[1] == "--check":
        report()
        print(f"{free_gb():.0f} GB of memory free")
    else:
        try:
            request(sys.argv[1])
        except SystemExit:
            raise
        except BaseException as e:   # the game shows the last line
            fail(f"{type(e).__name__}: {str(e).strip().splitlines()[-1][:150] if str(e).strip() else 'no reason given'}")
