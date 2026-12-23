#!/usr/bin/env python3
"""Runs every whole plugin in docs/PLUGINS.md in a hidden game: each must compile, load and do so without an error."""
import os, re, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path

root = Path(__file__).resolve().parent.parent
blocks = [re.sub(r'(?m)^    ', '', b).strip('\n') for b in re.findall(r'(?m)(?:^    .*\n|^\n(?=    ))+', (root / 'docs/PLUGINS.md').read_text())]
# Neighbouring indented blocks come as one; a `Mod` above a plugin is its mod.blood.
plugins = {}
for b in blocks:
    m = re.search(r'(?m)^namespace (\w+)', b)
    if m: plugins[m[1]] = (b[m.start():], b[:m.start()].strip())
home = Path(tempfile.mkdtemp(prefix='guide.', dir=root / '.build'))
for n, (code, mod) in plugins.items():
    d = home / 'plugins' / n
    d.mkdir(parents=True)
    (d / 'main.blood').write_text(code)
    if mod.startswith('Mod {'): (d / 'mod.blood').write_text(mod)
for d in ('sdk', 'docs'): (home / d).symlink_to(root / d)
env = {**os.environ, 'BLOODCRAFT_HOME': str(home), 'BLOODCRAFT_SOCKET': str(home / 's')}
log = open(home / 'log', 'w')
game = subprocess.Popen([root / '.build/bloodcraft', '--solo', '--fresh', '--hidden', '230', '--builds', '6', '--size', '320,200'], env=env, stdout=log, stderr=log)
def ask(*a): return subprocess.run([root / '.build/bcraft', *a], env=env, capture_output=True, text=True).stdout
state, end = {}, time.time() + 200    # compilers are slow when the machine is busy
while time.time() < end and game.poll() is None:
    state = dict(re.findall(r'(?m)^== (\w+) v\d+: (.*)', ask('plugins')))
    if len(state) == len(plugins) and not any('build' in s and 'error' not in s for s in state.values()): break
    time.sleep(.2)
time.sleep(.5)
state = dict(re.findall(r'(?m)^== (\w+) v\d+: (.*)', ask('plugins')))
bad = 0
for n in plugins:
    good = state.get(n) == 'running'
    bad += not good
    print(('ok   ' if good else 'FAIL ') + f'the guide\'s {n}' + ('' if good else f': {state.get(n)}'))
if not plugins: print('FAIL no plugins found in the guide'); bad = 1
game.send_signal(signal.SIGINT)
if game.wait() not in (0, 130, -2): print('FAIL the game exited badly'); bad += 1
if not bad: shutil.rmtree(home, ignore_errors=True)
sys.exit(bad > 0)
