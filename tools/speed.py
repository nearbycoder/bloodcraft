#!/usr/bin/env python3
"""speed.py [keep [NAME...]]   Has the game become slower? By counts a busy computer can't change, not by the clock.

The game plays a fixed piece of a fixed world with no window and says how much work it was: instructions of the main thread, draw
calls, bytes sent to the graphics chip, allocations. Each is compared with tests/speed.txt, which allows it a few hundredths more.
A check that fails is not always wrong: something new may be worth its price. Then say so with `tools/x speed keep NAME`, and in
the message of the landing. After making something faster, keep it too, so that nobody loses it again.
"""
import os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEPT = ROOT / 'tests/speed.txt'
GAME = os.environ.get('BLOODCRAFT_GAME', str(ROOT / '.build/bloodcraft'))
SCENE = ['--bench', '--blind', '--counts', '--radius', '12', '--size', '640,360']


def run(args, older=False):
    with tempfile.TemporaryDirectory(dir=ROOT / '.build') as home:
        env = {**os.environ, 'BLOODCRAFT_HOME': home, 'BLOODCRAFT_SOCKET': home + '/s', **({'BLOODCRAFT_GL': '41'} if older else {})}
        done = subprocess.run([GAME, *args], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=110)
    found = dict((n, int(v)) for n, v in re.findall(r'^count (\S+) (\d+)$', done.stdout, re.M))
    if done.returncode or not found: sys.exit(f'speed: FAIL {" ".join(args)} ended with {done.returncode}\n{done.stdout[-2000:]}')
    # A Mac's OpenGL can't draw many pieces of land with one order, so what goes to the driver is counted there too.
    return {'mac-' + n: v for n, v in found.items() if n.split('.')[1] in ('draws', 'bytes')} if older else found


def measure():
    with ThreadPoolExecutor() as pool: return {k: v for part in pool.map(run, [SCENE, ['--pieces', '--seed', '2026'], SCENE], [False, False, True]) for k, v in part.items()}


def kept():
    rows = [l.split() for l in KEPT.read_text().splitlines() if l.strip() and not l.startswith('#')] if KEPT.exists() else []
    return {n: (int(v), int(room.rstrip('%'))) for n, v, room in rows}


def least(a, b): return {n: min(a.get(n, v), v) for n, v in b.items()}


def main():
    was, now = kept(), measure()
    if sys.argv[1:2] == ['show']: [print(f'{n:28} {v}') for n, v in now.items()]; return
    if sys.argv[1:2] == ['keep']:
        now = least(measure(), now); only = sys.argv[2:]
        head = [l for l in KEPT.read_text().splitlines() if l.startswith('#')] if KEPT.exists() else []
        rows = [(n, v if not only or n in only or n not in was else was[n][0], was.get(n, (0, 10))[1]) for n, v in now.items()]
        KEPT.write_text('\n'.join(head + [f'{n:28} {v:12} {room}%' for n, v, room in rows]) + '\n'); print('kept', ', '.join(only) or 'all'); return
    worse = lambda: [n for n, (v, room) in was.items() if now.get(n) is None or now[n] > v * (100 + room) / 100 + 8]
    # What else goes on can add a little, never take away: once more before saying anything.
    if worse(): now = least(now, measure())
    counts = now.get('looking.instructions', 0) > 0 and now.get('generate.instructions', 0) > 0
    bad = [n for n in worse() if counts or 'instructions' not in n and not n.startswith('creatures')]
    for n in bad: print(f'speed: FAIL {n}: {now.get(n, "not measured")}, was {was[n][0]} and may be {was[n][1]}% more')
    better = [f'{n} {now[n]} (was {v})' for n, (v, room) in was.items() if n in now and v > 50 and now[n] < v * (100 - room) / 100]
    if better: print('speed: better: ' + ', '.join(better) + '. Keep it with: tools/x speed keep')
    if not counts: print('speed: this computer does not count instructions, so only the rest was compared')
    if bad: sys.exit('Faster again, or worth it? tools/x speed keep NAME, and say why in the message. See tools/speed.py.')
    print(f'speed: ok, {len(was)} counts')


main()
