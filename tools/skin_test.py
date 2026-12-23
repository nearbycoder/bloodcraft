#!/usr/bin/env python3
"""Dresses a player the way a person does: by asking an agent (a scripted stand-in), by wardrobe orders,
by pictures and by saving a file under a running game. Spends nothing."""
import concurrent.futures, os, shutil, struct, subprocess, sys, tempfile, time, zlib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
BCRAFT, GAME, TAILOR = ROOT / '.build/bcraft', ROOT / '.build/bloodcraft', ROOT / 'tools/agents/fake_tailor.py'
bad, good = [], 0


def expect(what, ok, more=''):
    global good
    if ok: good += 1
    else: bad.append(what); print(f'FAIL {what}: {str(more)[-900:]}')


class Home:
    def __init__(self, tailor=''):
        self.dir = Path(tempfile.mkdtemp(prefix='sk', dir=ROOT / '.build')); (self.dir / 'skins').mkdir()
        for f in (ROOT / 'skins').glob('*.skin'): shutil.copy(f, self.dir / 'skins')
        (self.dir / 'docs').symlink_to(ROOT / 'docs'); (self.dir / 'player.id').write_bytes(b'0123456789abcdef'); (self.dir / 'bin').mkdir()
        self.env = {**os.environ, 'BLOODCRAFT_HOME': str(self.dir), 'BLOODCRAFT_SOCKET': str(self.dir / 's'), 'PATH': f'{self.dir}/bin:/usr/bin:/bin', 'TAILOR': tailor, 'TAILOR_LOG': str(self.dir / 'asked')}
        if tailor: self.run('agent', 'add', 'tailor', 'command', str(TAILOR)); self.run('agent', 'use', 'tailor')
        self.run('skin', 'wear', 'saltwidow')
    def run(self, *a, secs=40): return subprocess.run([BCRAFT, *a], capture_output=True, text=True, env=self.env, timeout=secs)
    def skin(self, *a): r = self.run('skin', *a); r.all = r.stdout + r.stderr; return r
    @property
    def worn(self): return (self.dir / 'skins/me.skin').read_text()
    @property
    def asked(self): f = self.dir / 'asked'; return f.read_text().split('=====ASK=====\n')[1:] if f.exists() else []
    def close(self): shutil.rmtree(self.dir)


def png(path, w, h, at):
    raw = b''.join(b'\0' + b''.join(bytes(at(x, y)) for x in range(w)) for y in range(h))
    part = lambda k, d: struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + part(b'IDAT', zlib.compress(raw)) + part(b'IEND', b''))


def asking():
    def one(how, words, check):
        h = Home(how); before = h.worn; r = h.skin(*words.split()); expect('agent ' + how, check(h, r, before), (r.returncode, r.all, h.worn[:300])); h.close()
    red = lambda h: h.worn.startswith('skin red_coat')
    cases = [
        ('good', 'a plain figure in a "red" coat', lambda h, r, b: r.returncode == 0 and red(h) and 'Red coat' in r.all and len(h.asked) == 1 and 'a plain figure in a "red" coat' in h.asked[0] and '# Skins as text' in h.asked[0] and b.strip() in h.asked[0]),
        ('mends', 'a red coat', lambda h, r, b: r.returncode == 0 and red(h) and 'mending' in r.all and len(h.asked) == 2 and 'line 3' in h.asked[1] and 'line 4' in h.asked[1] and 'color coat nonsense' in h.asked[1]),
        ('never', 'a red coat', lambda h, r, b: r.returncode == 1 and h.worn == b and len(h.asked) == 3 and "couldn't get it right" in r.all),
        ('chatty', 'a red coat', lambda h, r, b: r.returncode == 0 and red(h) and len(h.asked) == 1 and 'I hope' not in h.worn),
        ('junk', 'a red coat', lambda h, r, b: r.returncode == 1 and h.worn == b),
        ('fails', 'a red coat', lambda h, r, b: r.returncode == 1 and h.worn == b and 'no key' in r.all),
        ('', 'a red coat', lambda h, r, b: r.returncode == 1 and h.worn == b and 'skin random' in r.all and 'skins/me.skin' in r.all),
        ('good', '@ivo a red coat', lambda h, r, b: r.returncode == 0 and h.worn == b and (h.dir / 'skins/me-ivo.skin').read_text().startswith('skin red_coat') and 'skin attendant' in h.asked[0]),
    ]
    with concurrent.futures.ThreadPoolExecutor(4) as p: list(p.map(lambda c: one(*c), cases))
    h = Home('good'); private = [str(h.dir), os.environ.get('USER', '-'), os.uname().nodename]; h.skin('a', 'red', 'coat'); expect('a prompt says nothing about the player or their files', h.asked and not any(len(p) > 2 and p in h.asked[0] for p in private), private); h.close()


def orders():
    h = Home('good')
    for words in (['picture', str(h.dir / 'p.png'), '--size', '9,9'], ['import', str(h.dir / 'me.jpg')], ['save', 'a', '/b'], ['wear', str(h.dir), 'now'], ['check', 'x.skin'][:1] + ['--all', str(h.dir)]):
        r = h.skin(*words); expect(f'`skin {words[0]}` with a file never reaches an agent', r.returncode == 1 and not h.asked, (words, r.all))
    r = h.skin('wear', 'a', 'red', 'hat'); expect('a wish may begin like an order', len(h.asked) == 1, r.all); h.close()
    h = Home(); first = h.worn
    r = h.skin('wear', 'mossback'); expect('wear', r.returncode == 0 and h.worn.startswith('skin mossback'), r.all)
    r = h.skin('undo'); expect('undo', h.worn == first, r.all)
    r = h.skin('undo', 'the', 'hat'); expect('words that only begin like an order are a wish', 'agent' in r.all.lower() and r.returncode == 1, r.all)
    r = h.skin('save', 'mine'); expect('save', (h.dir / 'skins/mine.skin').read_text() == first, r.all)
    r = h.skin('save', '../../x'); expect('a name is not a path', r.returncode == 1 and not (h.dir.parent / 'x.skin').exists(), r.all)
    r = h.skin('wear', '../docs/SKINS'); expect('nor is one to wear', r.returncode == 1, r.all)
    r = h.skin('save', 'mossback'); expect('a ready-made one is not overwritten', r.returncode == 1, r.all)
    r = h.skin('list'); expect('list', all(n in r.stdout for n in ('mine', 'choirbell', 'saltwidow')) and ' me' not in r.stdout, r.all)
    seen = {h.skin('random').stdout for _ in range(6)}; expect('random', len(seen) > 2, seen)
    r = h.skin('wear', 'lymphling'); r = h.skin('picture', str(h.dir / 'p.png')); expect('picture', (h.dir / 'p.png').stat().st_size > 9000, r.all)
    r = h.skin('export', str(h.dir / 'own.png')); was = h.worn; r = h.skin('import', str(h.dir / 'own.png')); expect('our own picture goes out and in', r.returncode == 0 and 'picture own.png' in h.worn and (h.dir / 'skins/own.png').exists(), r.all)
    png(h.dir / 'old.png', 64, 64, lambda x, y: (200, 40, 40, 255) if y < 16 and x < 32 else (40, 60, 200, 255) if y >= 16 and (x < 56) else (0, 0, 0, 0))
    r = h.skin('import', str(h.dir / 'old.png')); expect('a 64x64 one is mapped', r.returncode == 0 and 'picture old.png' in h.worn, r.all)
    was = h.worn; (h.dir / 'bad.png').write_bytes(b'\x89PNG\r\n\x1a\nnot really'); r = h.skin('import', str(h.dir / 'bad.png')); expect('a broken picture is refused', r.returncode == 1 and h.worn == was, r.all)
    png(h.dir / 'big.png', 300, 300, lambda x, y: (1, 2, 3, 255)); r = h.skin('import', str(h.dir / 'big.png')); expect('a picture of another size is refused', r.returncode == 1 and h.worn == was, r.all)
    h.close()
    picks = set()
    for i in range(6):
        h = Home(); (h.dir / 'skins/me.skin').unlink(); (h.dir / 'player.id').write_bytes(bytes([i * 37 % 256]) * 16); h.skin('status'); a = h.worn; h.skin('status'); expect('a newcomer keeps the look they were given', h.worn == a and 'attendant' not in a.splitlines()[0]); picks.add(a.splitlines()[0]); h.close()
    expect('newcomers differ', len(picks) > 2, picks)


def playing():
    """A real game with no window: the file is saved under it, and the console asks the agent."""
    h = Home('mends'); g = subprocess.Popen([GAME, '--solo', '--fresh', '--hidden', '600', '--size', '320,200'], env=h.env, stdout=open(h.dir / 'log', 'w'), stderr=subprocess.STDOUT)
    def until(what, cmd, want, secs=40):
        end = time.time() + secs; r = None
        while time.time() < end:
            r = h.run(*cmd)
            if want in r.stdout: return expect(what, True)
            time.sleep(.1)
        expect(what, False, (r and r.stdout + r.stderr, (h.dir / 'log').read_text()))
    try:
        until('the game starts', ['pos'], 'ok')
        f = h.dir / 'skins/me.skin'; f.write_text((ROOT / 'skins/pipewright.skin').read_text()); until('a saved file is worn at once', ['heard'], 'Pipewright')
        f.write_text('skin broken\nfill nowhere red\n'); until('a mistake is told with its line', ['heard'], 'line 2')
        # Through the game's own console, as `run skin ...` from an agent's tool would be.
        r = subprocess.run([BCRAFT, '-'], input='skin a red coat\n', capture_output=True, text=True, env=h.env, timeout=20)
        expect('the console hands a wish to the agent', 'thinking' in r.stdout, r.stdout + r.stderr); until('its mistakes are mended and the result is worn', ['heard'], 'Red coat'); until('it says so while playing', ['heard'], 'mending')
        expect('the file is what is worn', h.worn.startswith('skin red_coat'), h.worn[:200])
        r = subprocess.run([BCRAFT, '-'], input='skin reset nobody\nskin hide\nskin show\n', capture_output=True, text=True, env=h.env, timeout=20); expect('reset is for the server, hide for the screen', 'no player named' in r.stdout and 'ordinary look' in r.stdout, r.stdout)
    finally:
        g.send_signal(2)
        try: expect('the game ends well', g.wait(15) == 0, (h.dir / 'log').read_text())
        except subprocess.TimeoutExpired: g.kill(); expect('the game ends', False)
        h.close()


def leaving():
    """Whoever is still at work on a look stops when the player leaves the game."""
    h = Home('slow'); g = subprocess.Popen([GAME, '--solo', '--fresh', '--hidden', '600', '--size', '320,200'], env=h.env, stdout=open(h.dir / 'log', 'w'), stderr=subprocess.STDOUT); pid = h.dir / 'asked.pid'
    def wait(ok, secs):
        end = time.time() + secs
        while time.time() < end and not ok(): time.sleep(.1)
        return ok()
    def alive():
        try: return Path(f'/proc/{pid.read_text()}/stat').read_text().rsplit(') ', 1)[1][0] != 'Z'
        except OSError: return False
    try:
        expect('the game starts', wait(lambda: 'ok' in h.run('pos').stdout, 40)); subprocess.run([BCRAFT, '-'], input='skin a red coat\n', capture_output=True, text=True, env=h.env, timeout=20)
        expect('somebody is at work', wait(lambda: pid.exists() and pid.read_text() and alive(), 20), (h.dir / 'log').read_text())
    finally:
        g.send_signal(2)
        try: expect('the game ends well while they are', g.wait(20) == 0, (h.dir / 'log').read_text())
        except subprocess.TimeoutExpired: g.kill(); expect('the game ends', False)
        expect('and they are gone with it', wait(lambda: not alive(), 5)); h.close()


if __name__ == '__main__':
    t = time.time(); parts = {f.__name__: f for f in (asking, orders, playing, leaving)}; todo = [parts[n] for n in sys.argv[1:]] or list(parts.values())
    with concurrent.futures.ThreadPoolExecutor(4) as p:
        for r in [p.submit(f) for f in todo]: r.result()
    print(f'skins: {good} checks passed, {len(bad)} failed, {time.time() - t:.0f} s'); sys.exit(1 if bad else 0)
