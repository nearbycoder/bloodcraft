#!/usr/bin/env python3
"""Dresses a player the way a person does: by wardrobe orders, by pictures and by saving a file under a running game."""
import concurrent.futures, os, shutil, struct, subprocess, sys, tempfile, time, zlib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
BCRAFT, GAME = ROOT / '.build/bcraft', ROOT / '.build/bloodcraft'
bad, good = [], 0


def expect(what, ok, more=''):
    global good
    if ok: good += 1
    else: bad.append(what); print(f'FAIL {what}: {str(more)[-900:]}')


class Home:
    def __init__(self):
        self.dir = Path(tempfile.mkdtemp(prefix='sk', dir=ROOT / '.build')); (self.dir / 'skins').mkdir()
        for f in (ROOT / 'skins').glob('*.skin'): shutil.copy(f, self.dir / 'skins')
        (self.dir / 'docs').symlink_to(ROOT / 'docs'); (self.dir / 'player.id').write_bytes(b'0123456789abcdef'); (self.dir / 'bin').mkdir()
        self.env = {**os.environ, 'BLOODCRAFT_HOME': str(self.dir), 'BLOODCRAFT_SOCKET': str(self.dir / 's'), 'PATH': f'{self.dir}/bin:/usr/bin:/bin'}
        self.run('skin', 'wear', 'saltwidow')
    def run(self, *a, secs=40): return subprocess.run([BCRAFT, *a], capture_output=True, text=True, env=self.env, timeout=secs)
    def skin(self, *a): r = self.run('skin', *a); r.all = r.stdout + r.stderr; return r
    @property
    def worn(self): return (self.dir / 'skins/me.skin').read_text()
    def close(self): shutil.rmtree(self.dir)


def png(path, w, h, at):
    raw = b''.join(b'\0' + b''.join(bytes(at(x, y)) for x in range(w)) for y in range(h))
    part = lambda k, d: struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + part(b'IDAT', zlib.compress(raw)) + part(b'IEND', b''))


def orders():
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
    """A real game with no window: the file is saved under it, and the console takes orders."""
    h = Home(); g = subprocess.Popen([GAME, '--solo', '--fresh', '--hidden', '600', '--size', '320,200'], env=h.env, stdout=open(h.dir / 'log', 'w'), stderr=subprocess.STDOUT)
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
        r = subprocess.run([BCRAFT, '-'], input='skin wear choirbell\n', capture_output=True, text=True, env=h.env, timeout=20); expect('the console dresses you', 'Choirbell' in r.stdout and h.worn.startswith('skin choirbell'), r.stdout + r.stderr)
        r = subprocess.run([BCRAFT, '-'], input='skin reset nobody\nskin hide\nskin show\n', capture_output=True, text=True, env=h.env, timeout=20); expect('reset is for the server, hide for the screen', 'no player named' in r.stdout and 'ordinary look' in r.stdout, r.stdout)
    finally:
        g.send_signal(2)
        try: expect('the game ends well', g.wait(15) == 0, (h.dir / 'log').read_text())
        except subprocess.TimeoutExpired: g.kill(); expect('the game ends', False)
        h.close()


if __name__ == '__main__':
    t = time.time(); parts = {f.__name__: f for f in (orders, playing)}; todo = [parts[n] for n in sys.argv[1:]] or list(parts.values())
    with concurrent.futures.ThreadPoolExecutor(3) as p:
        for r in [p.submit(f) for f in todo]: r.result()
    print(f'skins: {good} checks passed, {len(bad)} failed, {time.time() - t:.0f} s'); sys.exit(1 if bad else 0)
