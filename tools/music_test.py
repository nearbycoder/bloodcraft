#!/usr/bin/env python3
"""Making music in the game, with stand-ins for the model: asks, waits, keeps and drops, in a hidden game of its own. Checks that
nothing a player types reaches a shell, and that a program that fails, writes rubbish or never ends does no harm."""
import json, os, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.makedirs(ROOT / '.build', exist_ok=True)
home = Path(tempfile.mkdtemp(prefix='music.', dir=ROOT / '.build'))
bad = []


def expect(what, ok, more=''):
    print(('ok   ' if ok else 'FAIL ') + what + ('' if ok else f': {str(more)[-300:]}'), flush=True)
    if not ok: bad.append(what)


def ask(line):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(30)
        s.connect(str(home / 's'))
        s.sendall(line.encode())
        s.shutdown(socket.SHUT_WR)
        got = b''
        while more := s.recv(65536): got += more
    return got.decode(errors='replace').strip()


def running():
    return subprocess.run(['pgrep', '-f', f'{home}/maker.py'], capture_output=True, text=True).stdout.split()


def gone(secs=20):
    """Whether the program ends. It takes a while on a busy machine; what counts is that it does."""
    end = time.time() + secs
    while running() and time.time() < end: time.sleep(0.2)
    return not running()


def until(want, secs=40):
    end = time.time() + secs
    while time.time() < end:
        got = ask('music')
        if want in got: return got
        time.sleep(0.3)
    return got


def models_here():
    """The ready script finds models that are on the computer already, and never writes beside them."""
    import importlib.util
    lab = home / 'their models'
    def put(path, text='x'):
        (lab / path).parent.mkdir(parents=True, exist_ok=True)
        (lab / path).write_text(text)
    for part in ('acestep-v15-turbo', 'vae', 'Qwen3-Embedding-0.6B'):
        put(f'ace/checkpoints/{part}/config.json', '{}')
        put(f'ace/checkpoints/{part}/model.safetensors', 'w' * 1200000)
    put('ace/checkpoints/acestep-v15-turbo/modeling.py', 'old')
    put('ace/acestep/handler.py')
    put('va/bin/python')
    hub = 'hub/models--OpenMOSS-Team--MOSS-SoundEffect-v2.0/snapshots/abc'
    put(f'{hub}/model_index.json', '{}')
    for part in ('transformer', 'text_encoder', 'vae'):
        put(f'{hub}/{part}/config.json', '{}')
        put(f'{hub}/{part}/a.safetensors')
    script = ROOT / 'tools/makers/make-audio.py'
    def check(**more):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(('BLOODCRAFT', 'HF_'))}
        return subprocess.run([sys.executable, str(script), '--check'], env=dict(clean, HOME=str(home / 'nobody'), BLOODCRAFT_HOME=str(home), HF_HUB_CACHE=str(lab / 'hub'), **more), capture_output=True, text=True).stdout
    none = check()
    expect('without a word about them, only the Hugging Face cache is found', 'music: not ready' in none and f'weights: {lab}/{hub}' in none, none)
    expect('another model\'s part of the same name is not taken', 'vae: missing' in none, none)
    expect('a folder named in the environment is found', 'music: ready' in (r := check(BLOODCRAFT_MODELS=str(lab))), r)
    (home / 'models').write_text(f'# where my models are\n{lab}\n')
    expect('and so is one named in the file `models`', 'music: ready' in (r := check()), r)
    before = {f: (f.stat().st_mtime_ns, f.stat().st_size) for f in lab.rglob('*')}
    spec = importlib.util.spec_from_file_location('maker_script', script)
    m = importlib.util.module_from_spec(spec)
    os.environ['BLOODCRAFT_MODELS'] = str(lab)
    spec.loader.exec_module(m)
    top = Path(m.shelf(m.find('music'), str(home / 'work')))
    del os.environ['BLOODCRAFT_MODELS']
    code, big = top / 'acestep-v15-turbo/modeling.py', top / 'vae/model.safetensors'
    expect('big files are linked and small ones copied', big.is_symlink() and not code.is_symlink(), top)
    code.write_text('new')
    shutil.rmtree(top)
    expect('nothing in the player\'s folder is changed, added or gone', before == {f: (f.stat().st_mtime_ns, f.stat().st_size) for f in lab.rglob('*')})
    (home / 'models').unlink()


MAKER = '''import json, shutil, sys, time
q = json.load(open(sys.argv[1])); w = q["prompt"]
open(sys.argv[1] + ".seen", "w").write(json.dumps(q))
if "fail" in w: print("the strings broke"); sys.exit(3)
if "rubbish" in w: open(q["out"], "wb").write(b"OggS" + bytes(range(256)) * 40); sys.exit(0)
if "nothing" in w: sys.exit(0)
if "huge" in w: open(q["out"], "wb").truncate(40000000); sys.exit(0)
if "stubborn" in w: import signal; signal.signal(signal.SIGTERM, signal.SIG_IGN); open(sys.argv[1] + ".deaf", "w").close()
if "forever" in w: time.sleep(600)
shutil.copy(%r, q["out"])
'''
models_here()
(home / 'plugins').mkdir()
(home / 'maker.py').write_text(MAKER % str(ROOT / 'tests/audio/tone.ogg'))
env = dict(os.environ, BLOODCRAFT_HOME=str(home), BLOODCRAFT_SOCKET=str(home / 's'), BLOODCRAFT_MAKER_MB='100')
log = open(home / 'log', 'w')
game = subprocess.Popen([os.environ.get('BLOODCRAFT_GAME') or str(ROOT / '.build/bloodcraft'), '--solo', '--fresh', '--hidden', '180', '--size', '320,200'], stdout=log, stderr=log, stdin=subprocess.DEVNULL, env=env, cwd=ROOT)
try:
    end = time.time() + 60
    while time.time() < end:
        try: ask('music'); break
        except OSError: time.sleep(0.3)
    expect('without a model it says how to get one', 'docs/MUSIC.md' in (r := ask('music slow harp')), r)
    (home / 'maker').write_text(f'# the program that makes music\n{sys.executable} {home}/maker.py\n')
    end = time.time() + 20
    while time.time() < end and 'docs/MUSIC.md' in (r := ask('music x')): time.sleep(0.5)
    expect('a prompt needs a few words', 'few words' in ask('music x'))
    nasty = f'mood=night slow "harp"; touch {home}/HACKED; $(touch {home}/HACKED) `touch {home}/HACKED` | \\ \'x\' ünïcode'
    expect('it starts', 'ok making' in (r := ask('music ' + nasty)), r)
    expect('it is ready', 'ready' in (r := until('ready')), r)
    seen = json.loads((home / '.build/maker/request.json.seen').read_text())
    expect('the words arrive whole', seen['prompt'] == nasty[len('mood=night '):] and seen['mood'] == 'night' and seen['kind'] == 'music', seen)
    expect('and reach no shell', not (home / 'HACKED').exists())
    expect('it is kept', 'ok kept' in (r := ask('music keep A quiet | harp')), r)
    lines = (home / 'music/music.list').read_text()
    expect('in the list, for its moment', lines.startswith('a_quiet_harp-1.ogg | A quiet   harp | night |') and (home / 'music/a_quiet_harp-1.ogg').exists(), lines)
    for word, why in (('fail', 'the strings broke'), ('rubbish', 'cannot be played'), ('nothing', 'without writing'), ('huge', 'over 12 MB')):
        ask(f'music one that will {word}')
        expect(f'{word}: says why', why in (r := until("didn't work")), r)
    ask('music one that takes forever')
    expect('one at a time', 'still making' in (r := ask('music another one')), r)
    ask('music stop'); time.sleep(1.5)
    expect('it can be given up', 'Making' not in (r := ask('music')), r)
    expect('and its program is gone', gone(), running())
    # Told to stop just as it starts: the program may not have run at all yet.
    for i in range(8):
        ask('music one that takes forever'); time.sleep(0.01 * i); ask('music stop')
    time.sleep(0.5)
    expect('nor does one stay that is stopped as it starts', gone(), running())
    ask('music a stubborn one that takes forever')
    end = time.time() + 20
    while not (home / '.build/maker/request.json.deaf').exists() and time.time() < end: time.sleep(0.1)
    ask('music stop')
    expect('one that will not listen is ended', gone(), running())
    expect('a sound starts', 'ok making' in (r := ask('sound heavy wooden door')), r)
    until('ready')
    expect('a sound needs a name the game knows', 'error' in ask('sound keep nosuchsound'))
    expect('a sound is kept', 'sounds like that now' in (r := ask('sound keep door_open')), r)
    expect('as a file', (home / 'music/effects/door_open').exists())
    expect('and forgotten', "game's own again" in (r := ask('sound forget door_open')) and not (home / 'music/effects/door_open').exists(), r)
    expect('names cannot leave the folder', 'error' in ask('sound forget ../music.list') and (home / 'music/music.list').exists())
    expect('from, often and skip still answer', 'often rarely' in ask('music often rarely') and 'from live' in ask('music from live') and ask('music skip').startswith('ok'))
    expect('the game is still there', ask('query player').startswith(('ok', '{')))
finally:
    game.terminate()
    try: game.wait(10)
    except subprocess.TimeoutExpired: game.kill()
    if not bad: shutil.rmtree(home)
print(f'{len(bad)} wrong' + (f', see {home}' if bad else ''))
sys.exit(1 if bad else 0)
