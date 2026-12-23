#!/usr/bin/env python3
"""Makes music with ACE-Step 1.5 and sounds with MOSS-SoundEffect 2 for Bloodcraft. Setup: docs/MUSIC.md.

    make-audio.py REQUEST.json      carries out one request (this is what the game runs)
    make-audio.py --check           says what is set up and what is missing
    make-audio.py --setup           lists what would be downloaded and how big it is, asks, then does it

Everything lives in one folder: $BLOODCRAFT_MODELS, or ~/.local/share/bloodcraft-models. Nothing is downloaded by a request, ever.
It uses the processor. BLOODCRAFT_MUSIC_ON_CHIP=yes lets songs use the graphics chip: faster, but it can freeze the picture.
Its last line of output is what the game tells the player when something fails."""
import glob, json, os, shutil, subprocess, sys, time

LAB = os.path.expanduser(os.environ.get("BLOODCRAFT_MODELS", "~/.local/share/bloodcraft-models"))
ACE, MOSS = os.path.join(LAB, "ace"), os.path.join(LAB, "moss")
PY = {"music": os.path.join(LAB, "va/bin/python"), "sound": os.path.join(LAB, "vm/bin/python")}
THREADS = max(1, min(6, (os.cpu_count() or 4) // 4))
MUSIC_MODEL = os.environ.get("BLOODCRAFT_MUSIC_MODEL", "acestep-v15-turbo")
MOSS_WEIGHTS = "OpenMOSS-Team/MOSS-SoundEffect-v2.0"
FEEL = {"day": "calm exploration", "dusk": "wistful evening", "night": "still, lonely night", "cave": "dark caves, echoing", "under": "underworld, low and majestic", "danger": "tense, being hunted, driving rhythm",
        "red": "ominous ritual, dread", "build": "light, playful, making things", "boss": "battle with a giant, huge drums", "title": "main theme, wonder", "storm": "storm, restless", "ice": "frozen and vast, crystalline",
        "far": "alien and strange", "train": "rolling train rhythm, hopeful"}


def fail(why):
    print(why, flush=True)
    sys.exit(1)


def missing(kind):
    if not os.path.exists(PY[kind]):
        return f"the {kind} model is not set up in {LAB}; run make-audio.py --setup"
    if kind == "music" and not os.path.isdir(os.path.join(ACE, "checkpoints", MUSIC_MODEL)):
        return f"the music model {MUSIC_MODEL} is not in {ACE}/checkpoints; run make-audio.py --setup"
    if kind == "sound" and not glob.glob(os.path.expanduser("~/.cache/huggingface/hub/models--OpenMOSS-Team--MOSS-SoundEffect-v2.0/snapshots/*")):
        return "the sound model has not been downloaded; run make-audio.py --setup"
    return ""


def free_gb():
    """Memory that is really free: the computer's, and the graphics chip's share of it where that can be told."""
    free = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo")}["MemAvailable"] / 1e6
    for card in glob.glob("/sys/class/drm/card*/device"):
        try:
            total, used = (int(open(f"{card}/mem_info_gtt_{k}").read()) for k in ("total", "used"))
            free = min(free, (total - used) / 1e9)
        except OSError:
            pass
    return free


def music(q):
    sys.path.insert(0, ACE)
    os.environ.update(ACESTEP_GENERATION_TIMEOUT="5400", ACESTEP_LM_BACKEND="pt",   # its own limit of ten minutes is meant for graphics chips
                      TOKENIZERS_PARALLELISM="false", PYTORCH_ALLOC_CONF="expandable_segments:True", MIOPEN_FIND_MODE="FAST", HF_HUB_OFFLINE="1")
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    import torch
    # The graphics chip is many times faster, but while a game draws on the same chip a song has hung it, and the driver
    # then restarts it for every program on the computer. So it is only used where the player says so.
    device = "cuda" if os.environ.get("BLOODCRAFT_MUSIC_ON_CHIP") == "yes" and torch.cuda.is_available() else "cpu"
    torch.set_num_threads(THREADS)
    model = AceStepHandler()
    print(model.initialize_service(project_root=ACE, config_path=MUSIC_MODEL, device=device, offload_to_cpu=device != "cpu", offload_dit_to_cpu=device != "cpu")[1], flush=True)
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
    work = os.path.dirname(q["out"])
    r = generate_music(model, None, p, GenerationConfig(batch_size=1, use_random_seed=False, seeds=[q["seed"]], audio_format="flac"), save_dir=os.path.join(work, "raw"))
    if not r.success:
        fail("the music model stopped: " + str(r.error).strip().splitlines()[-1][:150])
    return r.audios[0]["path"]


def sound(q):
    sys.path.insert(0, MOSS)
    os.environ.update(TORCHDYNAMO_DISABLE="1", HF_HUB_OFFLINE="1")
    import torch
    torch.set_num_threads(THREADS)
    # On the processor on purpose: on some graphics chips this model hangs the whole desktop.
    from moss_soundeffect_v2 import MossSoundEffectPipeline
    import soundfile
    pipe = MossSoundEffectPipeline.from_pretrained(MOSS_WEIGHTS, torch_dtype=torch.bfloat16, device="cpu")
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


def request(path):
    q = json.load(open(path))
    kind = q["kind"]
    # Only processor time nobody else wants. The game starts this with `nice`, but some systems set that back by program name.
    if hasattr(os, "SCHED_IDLE"):
        os.sched_setscheduler(0, os.SCHED_IDLE, os.sched_param(0))
    if os.environ.get("BLOODCRAFT_MUSIC_ON_CHIP") != "yes":
        os.environ.update(HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1")
    if kind not in PY:
        fail("this script makes music and sounds, nothing else")
    why = missing(kind)
    if why:
        fail(why)
    if os.path.realpath(sys.prefix) != os.path.realpath(os.path.dirname(os.path.dirname(PY[kind]))):
        os.execv(PY[kind], [PY[kind], os.path.abspath(__file__), path])
    need = 12 if kind == "music" else 10
    if free_gb() < need:
        fail(f"only {free_gb():.0f} GB of memory is free and the {kind} model wants {need}")
    finish(music(q) if kind == "music" else sound(q), q)
    print("done", flush=True)


def setup():
    here = shutil.disk_usage(os.path.dirname(LAB) if os.path.isdir(os.path.dirname(LAB)) else os.path.expanduser("~")).free / 1e9
    print(f"""This puts two open models in {LAB}:
  ACE-Step 1.5, for music: MIT licence, about 10 GB of weights and 15 GB of Python packages.
  MOSS-SoundEffect 2, for sounds: Apache-2.0, about 12 GB of weights and 16 GB of Python packages.
About 50 GB in all; {here:.0f} GB is free there. It needs git and uv (https://docs.astral.sh/uv).
They come from github.com, huggingface.co and pytorch.org. Nothing else is sent anywhere.""")
    for tool in ("git", "uv"):
        if not shutil.which(tool):
            fail(f"{tool} is not installed")
    which = input("Which graphics chip: amd, nvidia or none? ").strip().lower()
    index = {"amd": "rocm7.2", "nvidia": "cu128", "none": "cpu"}.get(which) or fail("amd, nvidia or none")
    if input("Download all of that now? Type yes: ").strip() != "yes":
        fail("Nothing was downloaded.")
    os.makedirs(LAB, exist_ok=True)

    def run(*a, **k):
        print("+", " ".join(a), flush=True)
        subprocess.run(a, check=True, cwd=LAB, **k)
    wheel = f"https://download.pytorch.org/whl/{index}"
    if not os.path.isdir(ACE):
        run("git", "clone", "--depth", "1", "https://github.com/ace-step/ACE-Step-1.5.git", "ace")
    if not os.path.isdir(MOSS):
        run("git", "clone", "--depth", "1", "https://github.com/OpenMOSS/MOSS-TTS.git", "moss")
    for v in ("va", "vm"):
        if not os.path.exists(os.path.join(LAB, v, "bin/python")):
            run("uv", "venv", "--python", "3.12", v)
        run("uv", "pip", "install", "--python", f"{v}/bin/python", "torch==2.11.0", "torchaudio==2.11.0", "torchvision", "--index-url", wheel)
    want = [l for l in open(os.path.join(ACE, "requirements.txt")).read().splitlines() if l.strip() and not l.startswith(("#", "-", "torch")) and not any(w in l for w in ("gradio", "tensorboard", "lightning"))]
    open(os.path.join(LAB, "want.txt"), "w").write("\n".join(want + ["pytorch-wavelets>=1.3.0", "pywavelets", "setuptools<72", "soundfile", "huggingface_hub"]) + "\n")
    run("uv", "pip", "install", "--python", "va/bin/python", "-r", "want.txt")
    run("uv", "pip", "install", "--python", "vm/bin/python", "numpy==1.26.4", "einops", "pillow", "tqdm", "safetensors", "transformers==4.57.1", "diffusers==0.37.1", "ftfy", "regex", "soundfile", "imageio", "descript-audiotools==0.7.2", "huggingface_hub", "modelscope", "pandas", "accelerate", "peft")
    run("va/bin/hf", "download", "ACE-Step/Ace-Step1.5", "--local-dir", "ace/checkpoints")
    run("vm/bin/hf", "download", MOSS_WEIGHTS)
    print(f"Ready. Put this line in the file `maker` in the game's folder:\n  python3 {os.path.abspath(__file__)}")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
    elif sys.argv[1] == "--setup":
        setup()
    elif sys.argv[1] == "--check":
        for k in PY:
            print(f"{k}: {missing(k) or 'ready'}")
        print(f"{free_gb():.0f} GB of memory free")
    else:
        try:
            request(sys.argv[1])
        except SystemExit:
            raise
        except BaseException as e:   # the game shows the last line
            fail(f"{type(e).__name__}: {str(e).strip().splitlines()[-1][:150] if str(e).strip() else 'no reason given'}")
