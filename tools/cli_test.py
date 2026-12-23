#!/usr/bin/env python3
"""Uses `bcraft` as a person would, against a hidden game of its own, and checks what the world says afterwards.
Also runs every example in docs/TOOLS.md marked `sh try`. `cli_test.py [ask|templates|plugins|book]` does one part, in a game of its own;
`tools/x cli` runs the parts side by side. -v says how long each took."""
import json, os, re, shutil, struct, subprocess, sys, tempfile, threading, time, zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BCRAFT = str(ROOT / '.build/bcraft')
bad, good, lock = [], 0, threading.Lock()


def expect(what, ok, more=''):
    global good
    with lock:
        if ok: good += 1
        else: bad.append(what); print(f'FAIL {what}: {str(more)[-500:]}')
    return ok


def b(*args, stdin=None, env=None):
    r = subprocess.run([BCRAFT, *map(str, args)], input=stdin, capture_output=True, text=True, timeout=60, env=env, stdin=None if stdin is not None else subprocess.DEVNULL)
    return r.returncode, r.stdout, r.stderr


def says(want, *args, code=0, **k):
    c, out, err = b(*args, **k)
    expect(f'bcraft {" ".join(map(str, args))[:70]} says {want!r}', c == code and want in out + err, f'exit {c}\n{out}{err}')
    return out


def picture(path, w, h, at):
    """A small PNG whose pixels come from at(x, y)."""
    def chunk(k, d): return struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
    rows = b''.join(b'\0' + b''.join(bytes(at(x, y)) for x in range(w)) for y in range(h))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


def errors(home):
    says('did you mean fill', 'fil', 0, 0, 0, 1, 1, 1, 'veinmoss', code=1)
    says('did you mean watch', 'wtach', code=1)
    says('did you mean bonebrick', 'set', 0, 90, 0, 'bonebrik', code=1)
    says('did you mean creature', 'new', 'abc', 'creatur', code=1)
    says('did you mean backup', 'world', 'bakcup', code=1)
    (home / 'none').write_text('x')
    says('did you mean turn', 'import', home / 'none', 0, 90, 0, 'trun=90', code=1)
    says("can't open", 'script', home / 'missing', code=1)
    says('no command called zzqq', 'help', 'zzqq', code=1)
    for a in (['script'], ['import'], ['export'], ['image'], ['plugin', 'install'], ['join'], ['completions'], ['new'], ['new', '../x']): expect(f'bcraft {" ".join(a)} explains itself', (r := b(*a))[0] == 1 and len(r[2]) > 15, r)
    lost = dict(os.environ, BLOODCRAFT_SOCKET=str(home / 'nobody'))
    says('bcraft play', 'pos', code=1, env=lost)
    says('fill X', 'help', 'fill', env=lost)
    says('Game commands', 'help', env=lost)


def answers(home):
    for q in ('player', 'world', 'region 0 60 0 3 62 3', 'creatures', 'machines', 'registry blocks', 'registry recipes'):
        c, out, _ = b('--json', 'query', *q.split())
        expect(f'--json query {q}', c == 0 and json.loads(out)['ok'] and isinstance(json.loads(out)['result'], dict), out[:300])
    c, out, _ = b('nonsense', '--json')
    expect('--json tells of failure', c == 1 and json.loads(out)['ok'] is False, out)
    c, out, _ = b('--json', '-', stdin='pos\n\nset 0 91 0 veinmoss\nget 0 91 0\n')
    expect('--json gives every line an answer', c == 0 and len(rs := [json.loads(l) for l in out.splitlines()]) == 3 and 'veinmoss' in rs[2]['reply'], out)
    says('ok x=', 'repl', stdin='pos\nbad words\n/get 0 60 0\nexit\nset 0 0 0 veinmoss\n')
    out = says('', 'complete', 'sp')
    expect('completion offers commands', 'spawn' in out.split() and 'sphere' in out.split(), out)
    says('bonebrick', 'complete', 'set', '1', '2', '3', 'bone')
    says('minigame', 'complete', 'new', 'x', 'mini')
    for sh in ('bash', 'zsh', 'fish'):
        c, out, _ = b('completions', sh)
        expect(f'{sh} completions', c == 0 and 'bcraft complete' in out)
        if shutil.which(sh): expect(f'{sh} accepts them', (r := subprocess.run([sh, '-n'], input=out, capture_output=True, text=True)).returncode == 0, r.stderr)
    line = 'source <("$0" completions bash); COMP_WORDS=(bcraft world ba); COMP_CWORD=2; _bcraft; echo "${COMPREPLY[*]}"'
    expect('bash completes for real', (r := subprocess.run(['bash', '-c', line, BCRAFT], capture_output=True, text=True, env=dict(os.environ, PATH=f'{ROOT}/.build:{os.environ["PATH"]}'))).stdout.strip() == 'backup', r)


def building(home):
    f = home / 'a.script'
    f.write_text('# a stair\ndefine step i\n  set {x + i} {100 + i} 40 veinmoss\nend\nfor i = 0 to n - 1\n  call step i\nend\nprint made {n}\n')
    says('made 5', 'script', f, 'x=40', 'n=5')
    says('veinmoss', 'get', 44, 104, 40)
    says('air', 'get', 45, 105, 40)
    says('set 41 101 40 veinmoss', 'script', f, 'x=40', 'n=3', 'dry=yes')
    f.write_text('set 0 95 0 veinmoss\n\nset 0 95 0 nosuch\nset 1 95 0 veinmoss\n')
    says('line 3', 'script', f, code=1)
    # Out and in again, turned a quarter, through a file.
    says('ok', 'fill', 60, 90, 60, 69, 94, 66, 'air'); says('ok', 'fill', 60, 90, 60, 64, 90, 62, 'bonebrick'); says('ok', 'set', 60, 91, 60, 'glowcap')
    says('105 blocks', 'export', home / 'box', 60, 90, 60, 66, 92, 64)
    says('schematic', 'import', home / 'box.schem', 80, 100, 60)
    says('bonebrick', 'get', 84, 100, 62); says('glowcap', 'get', 80, 101, 60)
    says('schematic', 'import', home / 'box.schem', 80, 110, 60, 'turn=90')
    says('glowcap', 'get', 84, 111, 60)
    says('blocks', 'export', home / 'mc', 60, 90, 60, 66, 92, 64, 'names=minecraft')
    says('schematic', 'import', home / 'mc.schem', 80, 118, 60)
    (home / 'map').write_text('stone_bricks = obsidian\n')
    says('schematic', 'import', home / 'mc.schem', 80, 121, 60, f'map={home}/map')
    says('obsidian', 'get', 84, 121, 62)
    says("can't read", 'import', f, 0, 90, 0, code=1)
    picture(home / 'p.png', 8, 4, lambda x, y: (250, 250, 250, 255) if x < 4 else (10, 10, 12, 255 if y else 0))
    says('picture: 28 blocks', 'image', home / 'p.png', 0, 100, 70, 'facing=south')
    left, right = b('get', 0, 100, 70)[1], b('get', 7, 100, 70)[1]
    expect('a picture has its colors on the right sides', left != right and 'air' not in left + right, left + right)
    says('air', 'get', 7, 103, 70)
    says("can't read", 'image', f, 0, 100, 70, code=1)


def templates(home):
    kinds = ['block', 'creature', 'machine', 'spell', 'minigame']
    for k in kinds: says(f'my{k}.blood', 'new', f'my{k}', k)
    says('already exists', 'new', 'myblock', code=1)
    end = time.time() + 75    # five builds in turn, on a machine that may be busy
    while time.time() < end:
        out = b('plugins')[1]
        if out.count(': running') >= 5 or 'error' in out: break
        time.sleep(0.1)
    expect('every template compiles and runs', out.count(': running') >= 5 and 'error' not in out, out)


def plugins(home):
    p = home / 'downloaded copy.txt'
    p.write_text('/// Someone else\'s.\nnamespace guest\npub fn on_event(e: sdk.Event) needs { sdk.Game } { if e.is("load") { sdk.run("defblock guest_block") } }\n')
    says('on this computer', 'plugin', 'install', p)
    says('--force', 'plugin', 'install', p, code=1)
    p.write_text(p.read_text().replace('e.is(', 'e.isnt('))
    says('did not build', 'plugin', 'install', p, '--force', code=1)
    says('guest is gone', 'plugin', 'remove', 'guest')
    says('running, version', 'plugin', 'rollback', 'guest')
    says('guest is off', 'plugin', 'disable', 'guest')
    says('did you mean pull', 'plugin', 'pul', 'x', code=1)
    folder = home / 'work'; (folder / 'api').mkdir(parents=True)
    (folder / 'main.blood').write_text('namespace duo\npub fn on_event(e: sdk.Event) needs { sdk.Game } { if e.is("load") { sdk.run("defblock duo_block glow=${light()}") } }\n')
    (folder / 'more.blood').write_text('namespace duo\npub fn light() -> i64 { 7 }\n'); (folder / 'mod.blood').write_text('Mod { name: "Duo", version: "1.0.0" }\n'); (folder / '.junk').write_text('x')
    says('duo is running, version 1', 'plugin', 'push', folder, '--note', 'first try')
    says('did you mean duo', 'plugin', 'remove', 'dou', code=1)
    expect('a folder arrives whole, without editor litter', sorted(q.name for q in (home / 'plugins/duo').iterdir() if q.name[0] != '.') == ['main.blood', 'mod.blood', 'more.blood'], list((home / 'plugins/duo').iterdir()))
    # Someone else changes it meanwhile.
    says('version 1', 'plugin', 'pull', 'duo', home / 'other')
    expect('what comes back is what went', (home / 'other/duo/more.blood').read_bytes() == (folder / 'more.blood').read_bytes())
    says('there already', 'plugin', 'pull', 'duo', home / 'other', code=1)
    (home / 'other/duo/more.blood').write_text('namespace duo\npub fn light() -> i64 { 9 }\n')
    says('version 2', 'plugin', 'push', home / 'other/duo')
    says('is at version 2', 'plugin', 'push', folder, code=1)
    says('first try', 'plugin', 'log', 'duo')
    # An editor that saves, and `watch` that sends.
    w = subprocess.Popen([BCRAFT, 'plugin', 'watch', str(home / 'other/duo')], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    lines = []
    t = threading.Thread(target=lambda: [lines.append(l) for l in w.stdout], daemon=True); t.start()
    def heard(want):
        end = time.time() + 60
        while time.time() < end and not any(want in l for l in lines): time.sleep(0.05)
        expect(f'plugin watch says {want!r}', any(want in l for l in lines), lines)
    heard('exactly that')
    (home / 'other/duo/more.blood').write_text('namespace duo\npub fn light() -> i64 { oops }\n'); heard('did not build')
    (home / 'other/duo/more.blood').write_text('namespace duo\npub fn light() -> i64 { 11 }\n'); heard('version 3')
    w.kill(); w.wait()
    says('duo is gone', 'plugin', 'remove', 'duo')
    p.write_text('hello'); says('not a plugin', 'plugin', 'install', p, code=1)


def watching(home):
    w = subprocess.Popen([BCRAFT, 'watch', '--json', 'say', 'chat', 'kill'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    expect('watch begins', 'Watching' in w.stderr.readline())
    quitter = subprocess.Popen([BCRAFT, 'watch'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True); quitter.stderr.readline(); quitter.kill(); quitter.wait()
    says('ok', 'say', 'hello "there" you')
    says('ok', 'spawn', 'clot', 8, 92, 8); says('ok', 'kill', 'clot')
    got = []
    def read():
        for l in w.stdout:
            got.append(json.loads(l))
            if any(g['event'] == 'say' and 'hello' in g['args'][0] for g in got): return
    t = threading.Thread(target=read, daemon=True); t.start(); t.join(5)
    expect('watch hears what is said, whole', {'event': 'say', 'args': ['hello "there" you']} in got, got)
    w.kill(); w.wait()
    says('ok', 'say', 'nobody listens now')


def worlds(home):
    says('home', 'world', 'backup')
    c, out, _ = b('--json', 'world', 'list')
    expect('worlds are listed', c == 0 and any(w['name'] == 'home' and w['bytes'] > 0 for w in json.loads(out)['worlds']), out)
    c, out, _ = b('--json', 'world', 'backup', 'home')
    file = Path(json.loads(out)['file'])
    expect('a backup is a whole copy', file.exists() and file.stat().st_size == json.loads(out)['bytes'] and file.parent.name == 'backups', out)
    says('no world called', 'world', 'backup', 'nowhere', code=1)
    says('already running', 'play', code=1)
    says('already running', 'server', code=1)


def book(home):
    """The examples in the guide, in order, exactly as printed."""
    text = (ROOT / 'docs/TOOLS.md').read_text() if (ROOT / 'docs/TOOLS.md').exists() else ''
    picture(home / 'sunset.png', 64, 40, lambda x, y: (255 - y * 3, 180 - y * 4, 60 + y * 3, 255))
    expect('the guide has examples', text.count('```sh try') >= 8)
    for part in re.findall(r'```sh try\n(.*?)```', text, re.S):
        r = subprocess.run(['bash', '-ec', part], capture_output=True, text=True, cwd=home, timeout=60, env=dict(os.environ, PATH=f'{ROOT}/.build:{os.environ["PATH"]}'))
        expect(f'docs/TOOLS.md: {part.strip()[:80]}', r.returncode == 0 and 'error' not in r.stdout, r.stdout + r.stderr)


PARTS = {'ask': (errors, answers, building, watching, worlds), 'templates': (templates,), 'plugins': (plugins,), 'book': (book,)}


def main():
    t0 = time.time()
    names = [a for a in sys.argv[1:] if a in PARTS] or list(PARTS)
    skins = subprocess.Popen(['bash', str(ROOT / 'tools/skins.sh')]) if 'book' in names else None    # beside the rest
    home = Path(tempfile.mkdtemp(prefix='cli.', dir=ROOT / '.build'))
    for d in ('plugins', 'worlds'): (home / d).mkdir()
    for d in ('sdk', 'docs'): (home / d).symlink_to(ROOT / d)
    os.environ.update(BLOODCRAFT_HOME=str(home), BLOODCRAFT_SOCKET=str(home / 'g.sock'))
    log = open(home / 'log', 'w')
    game = subprocess.Popen([BCRAFT, 'play', '--solo', '--fresh', '--creative', '--hidden', '230', '--size', '320,200'], stdout=log, stderr=log, stdin=subprocess.DEVNULL)
    try:
        for _ in range(2000):
            if b('pos')[0] == 0: break
            time.sleep(0.02)
        def guard(f):
            def run():
                t = time.time()
                try: f(home)
                except Exception as e: expect(f'{f.__name__} finishes', False, repr(e))
                if '-v' in sys.argv: print(f'{f.__name__} {time.time() - t:.1f} s')
            return run
        # The guide's examples want the world to themselves, so they come last.
        jobs = [threading.Thread(target=guard(f)) for n in names if n != 'book' for f in PARTS[n]]
        [j.start() for j in jobs]; [j.join() for j in jobs]
        if 'book' in names: guard(book)()
        expect('the game is still running', game.poll() is None and b('pos')[0] == 0)
    finally:
        # `play` stands between us and the game, so ask the game itself to stop.
        subprocess.run(['pkill', '-INT', '-P', str(game.pid)])
        try: expect('the game exits cleanly, and `play` with it', game.wait(10) == 0, (home / 'log').read_text()[-400:])
        except subprocess.TimeoutExpired: subprocess.run(['pkill', '-KILL', '-P', str(game.pid)]); game.kill(); expect('the game exits', False)
    if skins: expect('skins paint and can be put on', skins.wait() == 0)
    if not bad: shutil.rmtree(home, ignore_errors=True)    # a compiler may still be writing there
    print(f'{"ok  " if not bad else "FAIL"} cli {" ".join(names)}: {good} checks passed, {len(bad)} failed, {time.time() - t0:.1f} s')
    return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
