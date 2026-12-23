#!/usr/bin/env python3
"""How long a companion takes, from Enter to the last block, and where that time goes. One table, nothing spent.

    tools/x quick [RUNS] [cold] [--pace SECONDS] [--game PROGRAM] [NAMES]

A stand-in for the agent's program thinks for exactly PACE seconds a turn (tools/agents/paced.py), so everything beyond that is
ours. `heard`: the first thing to see over its head or in its body. `first`, `last`: the first and the last block changed.
`start`: until the agent's program has its question; it starts while the request is typed, so with `cold` it is made to start afterwards. `mind`: what its model took until then. `tools`: until the blocks are planned.
`body`: from there to the first block. `laying`: from the first to the last. `words`: the last words, which must not come before the last block. Middle of RUNS, in seconds."""
import json, os, re, shutil, statistics, sys, threading, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools')); sys.dont_write_bytecode = True
args = sys.argv[1:]; take = lambda n, d: (args.pop(args.index(n) + 1), args.remove(n))[0] if n in args else d
pace = float(take('--pace', '0.5')); game = take('--game', '')
if game: os.environ['BLOODCRAFT_GAME'] = os.path.abspath(game)
from play import Game
MOST = 25    # seconds for one request; whatever takes longer is shown without an end
runs = int(args.pop(0)) if args and args[0].isdigit() else 1
cold = 'cold' in args

# What is asked, what has to stand there first, and which words make a job without a model.
JOBS = {
    'one block': ('take that away do:set ~6 ~ ~ air', 'set ~6 ~ ~ bonebrick'),
    'a wall gone': ('that wall do:fill ~6 ~ ~-7 ~6 ~4 ~7 air', 'fill ~6 ~ ~-7 ~6 ~4 ~7 bonebrick'),
    'a hut': ('a hut', ''),
    'a house': ('a house do:hollow ~5 ~ ~-6 ~17 ~7 ~6 ribplank', ''),
    'a hall': ('a hall do:hollow ~6 ~ ~-20 ~46 ~18 ~20 bonebrick', ''),
    # Said in plain words: no model is asked, and the stand-in must stay unasked.
    'said: gone': ('take this away', 'set ~ ~1 ~-6 bonebrick', True),
    'said: move': ('move this wall 3 to the right', 'fill ~-3 ~ ~-6 ~11 ~4 ~-6 bonebrick', True),
    'said: glass': ('make this wall glass', 'fill ~-3 ~ ~-6 ~11 ~4 ~-6 bonebrick', True),
    'far off': ('far away do:hollow ~60 ~ ~-3 ~66 ~5 ~3 ribplank', ''),
}


def one(g, log, words, scene, mark, plain=False):
    """One request; the moments it went through, counted from Enter."""
    g.cmd('fill ~-3 ~ ~-22 ~48 ~20 ~22 air' if mark != 'far off' else 'fill ~56 ~-1 ~-6 ~70 ~10 ~6 air', 'companion ivo follow', *([scene] if scene else [])); time.sleep(1.5)
    log.write_text(''); g.do('tap /', 'type @ivo ' + words)
    at, stop, seen = {}, threading.Event(), []

    def answered(): now = g.cmd('heard'); return now != before and now.strip().splitlines()[-1].startswith('ivo:')

    def look():
        while not stop.is_set():
            r = g.cmd('companion ivo'); t = time.time()
            seen.append((t, r)); time.sleep(.004)
    before = g.cmd('heard'); said = len(before); t0 = time.time(); g.cmd('drive tap enter'); w = threading.Thread(target=look); w.start()
    end = time.time() + MOST
    while time.time() < end:
        r = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
        if any(q['what'] == 'done' for q in r) and seen and ', building ' not in seen[-1][1] and 'busy' not in seen[-1][1]: break
        if plain and answered(): break
        time.sleep(.02)
    until = time.time() + 5
    while not (answered() if plain else 'There it is.' in g.cmd('heard')[said - 200 if said > 200 else 0:]) and time.time() < until: time.sleep(.02)
    at['words'] = time.time() - t0; stop.set(); w.join()
    r = [json.loads(l) for l in log.read_text().splitlines()]; when = lambda n: next((q['t'] - t0 for q in r if q['what'] == n), None)
    left = [(t - t0, int(m.group(1)) if (m := re.search(r'(\d+) blocks left', s)) else None) for t, s in seen]
    at['heard'] = next((t - t0 for t, s in seen if 'busy with' in s or ', building ' in s), None)
    top = max((n for _, n in left if n), default=0); plan = next((q['t'] - t0 for q in r if q['what'] == 'answer'), None)
    begun = next((i for i, (_, n) in enumerate(left) if n), None)
    if plain: assert not r, 'a model was asked for a plain order'; at['heard'] = plan = left[begun][0] if begun is not None else at['words']    # one block may lie before we have looked twice
    at['first'] = next((t for t, n in left[begun:] if n != top and (n or 0) < top), None) if begun is not None else plan
    at['last'] = next((t for t, n in left[begun:] if not n), None) if begun is not None else plan
    asked, thought = when('asked'), when('thought')
    at.update(start=asked, mind=thought and asked and thought - asked, tools=plan and thought and plan - thought, body=at['first'] and plan and at['first'] - plan, laying=at['last'] and at['first'] and at['last'] - at['first'], blocks=top)
    at['size'] = next((q for q in r if q['what'] == 'asked'), {}); at['asked'] = next((q['words'] for q in r if q['what'] == 'asked'), 0)
    return at


def main():
    d = ROOT / '.build/play/quick-bin'; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True); (d / 'claude').symlink_to(ROOT / 'tools/agents/paced.py'); log = d / 'log'
    # Whoever runs this may be signed in to a real agent. It must never be found: only the stand-in, and a home of its own.
    own = d / 'home'; own.mkdir(); real = [f'{b}/{n}' for b in ('/usr/bin', '/bin') for n in ('codex', 'pi', 'opencode', 'gemini') if os.path.exists(f'{b}/{n}')]
    if real: print('leaving alone:', *real)
    g = Game('quick', '--creative', '--hidden', '300', size='640,360', env={'PATH': f'{d}:/usr/bin:/bin', 'BLOODCRAFT_ONLY_PATH': '1', 'HOME': str(own), 'CODEX_HOME': str(own / 'codex'), 'CLAUDE_CONFIG_DIR': str(own / 'claude'), 'PACE': str(pace), 'PACE_LOG': str(log)})
    if cold: (Path(g.home) / '.agents').mkdir(mode=0o700, exist_ok=True); (Path(g.home) / '.agents/agents.json').write_text('{"first":"claude","ahead":false,"list":[{"name":"claude","preset":"claude"}]}')
    cols = ['blocks', 'heard', 'first', 'last', 'start', 'mind', 'tools', 'body', 'laying', 'words']
    try:
        g.cmd('time 0.3', 'fill ~-8 ~-1 ~-24 ~50 ~-1 ~24 bonestone', 'fill ~-8 ~ ~-24 ~50 ~22 ~24 air', 'companion ivo call'); time.sleep(2)
        print(f'model: {pace} s a turn{", started cold" if cold else ""}; load {os.getloadavg()[0]:.0f}; middle of {runs}\n' + ' ' * 13 + ''.join(f'{c:>8}' for c in cols), flush=True)
        for n in [a for a in args if a in JOBS] or JOBS:
            all_ = [one(g, log, *JOBS[n][:2], n, *JOBS[n][2:]) for _ in range(runs)]
            mid = lambda c: (lambda v: f'{statistics.median(v):8.2f}' if v and c != 'blocks' else f'{statistics.median(v):8.0f}' if v else '       -')([a[c] for a in all_ if a.get(c) is not None])
            print(f'{n:13}' + ''.join(mid(c) for c in cols), flush=True)
        assert all_[0].get('size') or n.startswith('said'), 'something else than the stand-in was asked'
        print(f"read each turn: instruction {all_[0]['size'].get('mind')} letters, tools {all_[0]['size'].get('tools')}, first message {all_[0]['asked']}")
    finally: g.quit()


if __name__ == '__main__': main()
