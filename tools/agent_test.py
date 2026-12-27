#!/usr/bin/env python3
"""Drives `bcraft agent` with fakes of all three kinds, good and hostile, and holds it to docs/AGENTS.md. Spends nothing."""
import concurrent.futures, http.server, json, os, shutil, stat, subprocess, sys, tempfile, threading, time
from pathlib import Path
os.environ['BLOODCRAFT_ONLY_PATH'] = '1'    # never the real agent of whoever runs this: it is signed in and costs money
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'examples/agents')); sys.dont_write_bytecode = True
import agent_server
BCRAFT, FAKE, OTHERS = ROOT / '.build/bcraft', ROOT / 'tools/agents/fake_cli.py', ROOT / 'tools/agents/fake_others.py'
bad, good, lock = [], 0, threading.Lock()


def expect(what, ok, more=''):
    global good
    with lock:
        if ok: good += 1
        else: bad.append(what); print(f'FAIL {what}: {str(more)[:600]}')
    return ok


class Home:
    """A game folder and a home of its own, with a `claude` that is the fake. The real programs of whoever runs this are never found."""
    def __init__(self, only=None, **env):
        self.dir = Path(tempfile.mkdtemp(prefix='ag', dir=ROOT / '.build')); (self.dir / 'bin').mkdir(); (self.dir / 'me').mkdir()
        (self.dir / 'bin' / (only or 'claude')).symlink_to(OTHERS if only else FAKE)
        self.env = {**os.environ, 'HOME': str(self.dir / 'me'), 'BLOODCRAFT_ONLY_PATH': '1', 'BLOODCRAFT_HOME': str(self.dir), 'BLOODCRAFT_SOCKET': str(self.dir / 's'), 'PATH': f'{self.dir}/bin:/usr/bin:/bin', 'FAKE_LOG': str(self.dir / 'log'), 'CLAUDECODE': '1', **env}
    def agent(self, *a, secs=90, **k): return subprocess.run([BCRAFT, 'agent', *a], capture_output=True, text=True, env=self.env, timeout=secs, **k)
    def job(self, secs=90, **more):
        j = dict(id='j1', who='ivo', asker='tester', ask='hello', prompt='{}\nhello', mind='You are ivo.', place={'in_front': [1, 2, 3]}, session='11111111-1111-4111-8111-111111111111', resume=False, picture='', sock=str(self.dir / 's'), home=str(self.dir), agent='') | more
        f = self.dir / 'job'; f.write_text(json.dumps(j)); t = time.time()
        r = self.agent('run', str(f), secs=secs)
        return [json.loads(l) for l in r.stdout.splitlines()], time.time() - t
    def log(self): return [json.loads(l) for l in (self.dir / 'log').read_text().splitlines()]
    def close(self): shutil.rmtree(self.dir)


last = lambda ev: (ev[-1]['event'], ev[-1].get('why', '')) if ev else ('silence', '')
said = lambda ev: ' '.join(e['text'] for e in ev if e['event'] == 'says')
alive = lambda mark: subprocess.run(['pgrep', '-f', mark], capture_output=True, text=True).stdout.split()


def settings():
    h = Home(); r = h.agent('list'); expect('a known program that is installed is offered', '* claude' in r.stdout, r)
    r = h.agent('add', 'box', 'server', 'http://8.8.8.8/job'); expect('plain http to the internet is refused', r.returncode and 'https' in r.stderr, r)
    r = h.agent('add', 'box', 'server', 'http://192.168.7.7/job'); expect('plain http at home is allowed with a warning', not r.returncode and 'plain http' in r.stdout, r)
    r = h.agent('add', 'odd', 'command', 'my prog', '--x=a b', '{prompt}'); expect('a custom command is warned about', 'shell' in r.stdout, r)
    c = json.loads((h.dir / '.agents/agents.json').read_text()); expect('words keep their spaces', [a for a in c['list'] if a['name'] == 'odd'][0]['args'] == ['my prog', '--x=a b', '{prompt}'], c)
    r = h.agent('token', 'box', input='s3cret\n'); f = h.dir / '.agents/box.token'; expect('a token is kept for its owner only', stat.S_IMODE(f.stat().st_mode) == 0o600 and 's3cret' not in r.stdout + r.stderr, r)
    expect('settings are private', stat.S_IMODE((h.dir / '.agents/agents.json').stat().st_mode) == 0o600 and stat.S_IMODE((h.dir / '.agents').stat().st_mode) == 0o700)
    h.agent('use', 'box', 'for', 'rook'); r = h.agent('list'); expect('a companion can have its own', 'for rook' in r.stdout, r)
    h.close(); h = Home(PATH='/nowhere'); (h.dir / 'bin/claude').unlink(); ev, _ = h.job(); expect('nobody set up is explained', last(ev)[0] == 'failed' and 'Nobody is set up' in last(ev)[1], ev); h.close()


def commands():
    def one(what, fake, check, secs=60, limits=(), **job):
        h = Home(FAKE=fake, **({'FAKE_AS': 'x'} if fake in ('lines', 'text', 'fail') else {}))
        if fake in ('lines', 'text', 'fail'): h.agent('add', 'mine', 'command', ('lines:' if fake == 'lines' else '') + str(FAKE), *(['--say', '{ask}'] if fake == 'text' else [])); h.agent('use', 'mine')
        for k, v in limits: h.agent('limit', k, v)
        ev, t = h.job(secs, **job); expect(what, check(ev, h, t), (ev[-3:], t)); left = alive(str(h.dir)); expect(what + ': nothing is left running', not left, left); h.close()
    def dumb(ev, h, _):
        a = h.log()[0]; v = a['argv']
        return last(ev)[0] == 'done' and 'Hello from the fake' in said(ev) and v[v.index('--tools') + 1] == '' and '--restricted' in v and '--strict-mcp-config' in v and a['claudecode'] is None and not any('hello' in x for x in v)
    cases = [
        ('claude is started with nothing but the game', 'dumb', dumb),
        ('a program with a shell is stopped', 'shell', lambda ev, h, t: last(ev)[0] == 'failed' and 'Bash' in last(ev)[1]),
        ('one that hangs is stopped', 'hang', lambda ev, h, t: last(ev)[0] == 'failed' and 'quiet' in last(ev)[1] and t < 12, 60, [('quiet', '1')]),
        ('one that floods is stopped', 'flood', lambda ev, h, t: last(ev)[0] == 'failed' and 'too much' in last(ev)[1] and len(ev) < 60, 40),
        ('one that dies is reported', 'dies', lambda ev, h, t: last(ev)[0] == 'failed' and '9' in last(ev)[1]),
        ('an empty purse is explained', 'broke', lambda ev, h, t: '0.50 buys' in last(ev)[1] and any(e['event'] == 'cost' for e in ev)),
        ('an agent can speak our own lines', 'lines', lambda ev, h, t: said(ev) == 'Hello from lines.' and last(ev)[0] == 'done'),
        ('plain words will do', 'text', lambda ev, h, t: '--say | ; touch x $(id)' in said(ev) and last(ev)[0] == 'done' and not (h.dir / '.agents/run/ivo/x').exists(), 60, [], ),
        ('a program that fails says why', 'fail', lambda ev, h, t: 'no key' in last(ev)[1] or 'no key' in said(ev)),
    ]
    with concurrent.futures.ThreadPoolExecutor(4) as p: list(p.map(lambda c: one(*c, **({'ask': '; touch x $(id)'} if c[1] == 'text' else {})), cases))
    h = Home(FAKE='lost'); ev, _ = h.job(resume=True); expect('a lost session starts afresh', last(ev)[0] in ('done', 'failed') and len(h.log()) == 2 and '--session-id' in h.log()[1]['argv'], ev); h.close()
    h = Home(); h.agent('add', 'gone', 'command', 'no-such-program'); h.agent('use', 'gone'); ev, _ = h.job(); expect('a missing program is named', "can't find `no-such-program`" in last(ev)[1], ev); h.close()


def presets():
    """Every known program: a job, one that goes on from it, a stop in the middle, one text, and the ways it was seen to fail."""
    def one(c):
        me, old = c; h = Home(me); h.agent('add', me); said_ok = lambda ev: last(ev)[0] == 'done' and f'Hello from {me}.' in said(ev)
        ev, _ = h.job(); expect(f'{me}: reaches the game', said_ok(ev) and any(e['event'] == 'working' for e in ev), (ev, h.log()))
        ready = [e['session'] for e in ev if e['event'] == 'ready'][0]; ev, _ = h.job(session=ready, resume=True); expect(f'{me}: goes on with a talk', said_ok(ev) and 'I remember.' in said(ev), (ev, h.log()[-1]))
        expect(f'{me}: what was asked is in no argument', all('hello' not in ' '.join(l['argv']) for l in h.log()), h.log())
        r = h.agent('test'); expect(f'{me}: a test uses a tool', r.returncode == 0 and '"on":"crew"' in r.stdout, r)
        r = h.agent('ask', 'skin', 'a red coat'); expect(f'{me}: one text, without tools', r.returncode == 0 and 'a red coat' in r.stdout and '```' not in r.stdout, r)
        h.env['FAKE'] = 'cut'; ev, _ = h.job(); expect(f'{me}: tools that never arrive are a failure', last(ev)[0] == 'failed' and f'agent test {me}' in last(ev)[1], ev)
        r = h.agent('test'); expect(f'{me}: a test notices', r.returncode == 1 and 'could talk and not build' in r.stdout, r)
        h.env['FAKE'] = 'hang'; f = h.dir / 'job'; p = subprocess.Popen([BCRAFT, 'agent', 'run', str(f)], env=h.env, stdout=subprocess.DEVNULL, start_new_session=True)
        for _ in range(100):
            try:
                if 'think' in (h.dir / '.agents/run/ivo/out.log').read_text(): break
            except FileNotFoundError: pass    # not there yet, or just being made anew
            time.sleep(.1)
        os.killpg(p.pid, 15); p.wait(); time.sleep(.5); expect(f'{me}: is gone when stopped', not alive(str(h.dir)), alive(str(h.dir)))
        h.env.update(FAKE='broken', FAKE_VERSION=old); n = len(h.log()); (h.dir / '.agents/versions').unlink(missing_ok=True); ev, _ = h.job()
        expect(f'{me}: one that is too old is never started, and says how to update', last(ev)[0] == 'failed' and old in last(ev)[1] and 'or newer' in last(ev)[1] and 'pdate' in last(ev)[1] and len(h.log()) == n, ev); h.close()
    with concurrent.futures.ThreadPoolExecutor(4) as p: list(p.map(one, [('codex', '0.177.9'), ('pi', '0.75.5'), ('opencode', '1.18.3'), ('gemini', '0.39.0')]))
    h = Home(FAKE_VERSION='2.1.294 (Claude Code)'); c = h.dir / 'bin/claude'; c.unlink(); shutil.copy(FAKE, c); ev, _ = h.job(); expect('claude: one that is too old is never started', '2.1.294' in last(ev)[1] and not (h.dir / 'log').exists(), ev)
    h.env['FAKE_VERSION'] = '2.1.356 (Claude Code)'; h.env['FAKE'] = 'dumb'; ev, _ = h.job(); expect('what a program said of itself is kept', '2.1.294' in last(ev)[1], ev)
    c.unlink(); shutil.copy(FAKE, c); ev, _ = h.job(); expect('until it is another file', last(ev)[0] == 'done', ev)
    h.env['FAKE_VERSION'] = 'who knows'; os.utime(c, (1, 1)); ev, _ = h.job(); expect('one that hides its version is not started', "didn't say which version" in last(ev)[1] and 'who knows' in last(ev)[1], ev); h.close()
    for how, want in (('idle', 'done'), ('deaf', 'failed')): h = Home(FAKE=how); ev, _ = h.job(); expect(f'an agent that is {how} ends as {want}', last(ev)[0] == want and (how == 'idle' or 'nothing was done' in last(ev)[1]), ev); r = h.agent('test'); expect(f'{how}: a test ' + ('fails without a tool call' if how == 'idle' else 'only asks that one arrives'), r.returncode == (how == 'idle'), r); h.close()


def ahead():
    """A program that is started before there is anything to do, and only told then."""
    def begin(h, **more):
        j = dict(id='j1', who='ivo', asker='', ask='', prompt='', mind='You are ivo.', place={}, session='11111111-1111-4111-8111-111111111111', resume=False, picture='', sock=str(h.dir / 's'), home=str(h.dir), agent='') | more
        (h.dir / '.agents').mkdir(mode=0o700, exist_ok=True); f = h.dir / 'job'; f.write_text(json.dumps(j)); p = subprocess.Popen([BCRAFT, 'agent', 'ahead', str(f)], env=h.env, stdout=subprocess.PIPE, text=True, start_new_session=True)
        return p, j
    def waits(h):
        end = time.time() + 40
        while time.time() < end and not alive(f"{h.dir}/bin/"): time.sleep(.02)
        time.sleep(.5)
    def tell(h, j, **more): t = h.dir / '.agents/ivo.new'; t.write_text(json.dumps(j | dict(ask='hello', prompt='{}\nhello') | more)); t.rename(h.dir / '.agents/ivo.told')
    def ends(p): out, _ = p.communicate(timeout=60); return [json.loads(l) for l in out.splitlines()]
    for me in ('claude', 'codex'):
        h = Home(None if me == 'claude' else me, FAKE='good' if me == 'codex' else 'dumb'); h.agent('add', me); p, j = begin(h); waits(h); before = h.dir / '.agents/run/ivo/ahead.log'
        expect(f'{me}: waits, and has said nothing', p.poll() is None and before.read_text() == '', before.read_text()); tell(h, j); ev = ends(p)
        expect(f'{me}: does what it is told then', last(ev)[0] == 'done' and f'Hello from' in said(ev), ev); expect(f'{me}: by the one that waited', len(h.log()) == 1, h.log())
        expect(f'{me}: what was told is not left lying', not (h.dir / '.agents/ivo.told').exists()); left = alive(str(h.dir)); expect(f'{me}: nothing is left of it', not left, left)
        p, j = begin(h); waits(h); [os.kill(int(q), 9) for q in alive(str(h.dir / 'bin' / me))]; time.sleep(.2); tell(h, j); ev = ends(p); expect(f'{me}: one that ended while it waited is made up for', last(ev)[0] == 'done', ev)
        p, j = begin(h); waits(h); tell(h, j, session='22222222-2222-4222-8222-222222222222'); ev = ends(p); expect(f'{me}: never goes on with another talk', ev == [], ev)
        p, j = begin(h); waits(h); os.killpg(p.pid, 15); p.wait(); time.sleep(.5); left = alive(str(h.dir)); expect(f'{me}: is gone when it is let go', not left, left)
        # The game, killed as hard as can be: nothing may stay, since it would hold memory for ever.
        r = subprocess.Popen([sys.executable, '-c', 'import subprocess, sys, time; subprocess.Popen(sys.argv[1:], stdout=subprocess.DEVNULL, start_new_session=True); time.sleep(99)', str(BCRAFT), 'agent', 'ahead', str(h.dir / 'job')], env=h.env); waits(h); expect(f'{me}: starts under a game', alive(f'{h.dir}/bin/')); r.kill(); r.wait(); time.sleep(1.5); left = alive(str(h.dir)); expect(f'{me}: ends with the game', not left, left); h.close()
    h = Home(FAKE_VERSION='2.1.294 (Claude Code)'); p, j = begin(h); ev = ends(p); expect('one that is too old is not kept waiting either', ev == [] and not (h.dir / 'log').exists(), ev); h.close()
    h = Home('gemini'); h.agent('add', 'gemini'); p, j = begin(h); ev = ends(p); expect('nor one that nobody has watched waiting', ev == [] and not (h.dir / 'log').exists(), ev); h.close()
    h = Home(); r = h.agent('careful'); expect('careful can be chosen', 'takes its time' in r.stdout and '"careful"' in (h.dir / '.agents/agents.json').read_text(), r); r = h.agent('ahead', 'off'); expect('and nothing started early', r.returncode == 0 and '"ahead":false' in (h.dir / '.agents/agents.json').read_text(), r); h.close()


def finding():
    """Programs a player installed, for a game that was opened from an icon and got a PATH that knows none of them."""
    icon = '/usr/bin:/bin:/usr/sbin:/sbin'
    def one(where):
        h = Home('codex', PATH=icon, BLOODCRAFT_ONLY_PATH='0', BLOODCRAFT_ASK_SHELL='0'); d = h.dir / 'me' / where; d.mkdir(parents=True); (h.dir / 'bin/codex').unlink()
        # As npm makes them: a script that looks for `node`, which is only beside it.
        (d / 'codex').write_text(f'#!/usr/bin/env node\n'); (d / 'node').write_text(f'#!/bin/sh\nshift\nexec -a codex /usr/bin/python3 -c "import sys; sys.argv[0] = \'codex\'; exec(open(\'{OTHERS}\').read())" "$@"\n'); [(d / n).chmod(0o755) for n in ('codex', 'node')]
        r = h.agent('list'); expect(f'found in ~/{where}', 'codex' in r.stdout and 'not installed' not in r.stdout, r); h.agent('use', 'codex'); ev, _ = h.job(); expect(f'started from ~/{where}, with its node', last(ev)[0] == 'done', ev); h.close()
    with concurrent.futures.ThreadPoolExecutor(4) as p: list(p.map(one, ['.local/bin', 'bin', '.opencode/bin', '.bun/bin', '.cargo/bin', '.volta/bin', '.local/share/mise/installs/node/22.9.0/bin', '.local/share/mise/installs/npm-openai-codex/0.179.0/bin', '.local/share/mise/shims', '.nvm/versions/node/v22.9.0/bin', '.local/share/fnm/node-versions/v22.9.0/installation/bin', 'Library/Application Support/fnm/node-versions/v22.9.0/installation/bin', '.asdf/shims', '.asdf/installs/nodejs/22.9.0/bin']))
    h = Home('codex', PATH=icon, BLOODCRAFT_ONLY_PATH='0', BLOODCRAFT_ASK_SHELL='0'); (h.dir / 'bin/codex').unlink()
    for v, n in (('v9.11.1', '0.100.0'), ('v22.9.0', '0.150.0'), ('v22.10.0', '0.160.0')): d = h.dir / 'me/.nvm/versions/node' / v / 'bin'; d.mkdir(parents=True); (d / 'codex').write_text(f'#!/bin/sh\necho {n}\n'); (d / 'codex').chmod(0o755)
    h.agent('add', 'codex'); ev, _ = h.job(); expect('of several, the newest', '0.160.0' in last(ev)[1], ev); h.close()
    # And in a test that says so, only from PATH: the real programs of whoever runs it cost money.
    h = Home('codex', PATH=icon); (h.dir / 'bin/codex').unlink(); (h.dir / 'me/.local/bin').mkdir(parents=True); shutil.copy(OTHERS, h.dir / 'me/.local/bin/codex'); r = h.agent('add', 'codex'); expect('a test finds nobody else', "can't find codex" in r.stdout, r); h.close()
    # Never from where the game stands, a world or a plugin.
    h = Home('codex', PATH='.:bin::plugins/x', BLOODCRAFT_ONLY_PATH='0', BLOODCRAFT_ASK_SHELL='0'); [(h.dir / d).mkdir(parents=True) for d in ('plugins/x', 'worlds/w')]
    for d in ('.', 'plugins/x', 'worlds/w'): shutil.copy(OTHERS, h.dir / d / 'codex')
    h.env['PATH'] += f':{h.dir}:{h.dir}/plugins/x:{h.dir}/worlds/w'; r = h.agent('add', 'codex', cwd=h.dir); expect('nothing is found in the current folder, a world or a plugin', "can't find codex" in r.stdout, r); h.close()
    # The login shell knows more, may talk a lot, and may never answer.
    def shell(what, rc, check):
        h = Home('codex', PATH=icon, BLOODCRAFT_ONLY_PATH='0', BLOODCRAFT_ASK_SHELL='0'); sh = h.dir / 'zsh'; sh.write_text(f'#!/bin/sh\n[ "$1$2$3" = "-l-i-c" ] || exit 3\n{rc}\neval "$4"\n'); sh.chmod(0o755); h.env.update(SHELL=str(sh), BLOODCRAFT_ASK_SHELL='1'); h.env.pop('SHLVL', None)
        t = time.time(); r = h.agent('list', start_new_session=True); t = time.time() - t; time.sleep(.2); expect(what, check('Installed but not set up' in r.stdout or 'codex  Codex' in r.stdout, t), (r, t)); left = alive(str(h.dir)); expect(what + ': no shell is left', not left, left); h.close()
    with concurrent.futures.ThreadPoolExecutor(4) as p:
        for r in [p.submit(shell, *c) for c in [
            ('the login shell is asked', 'echo "Welcome!"; env; PATH="$PWD/../bin:$PATH"; export PATH', lambda ok, t: ok),
            ('a shell that talks without end is given up', 'yes PATH=/nowhere', lambda ok, t: not ok and t < 15),
            ('a shell that never answers is given up', 'sleep 79.9', lambda ok, t: not ok and t < 15),
            ('a shell that reads the keyboard gets none', 'read x; PATH="$PWD/../bin:$PATH"', lambda ok, t: ok)]]: r.result()


def texts():
    """One text from the player's agent: no tools, whole, with limits, and nothing left behind."""
    def one(what, check, how='writes', model=None, server=None, custom=False, secs='60'):
        h = Home(FAKE=how, **({'FAKE_AS': 'x'} if custom else {})); s = None
        if custom: h.agent('add', 'mine', 'command', str(FAKE)); h.agent('use', 'mine')
        if model or server: s, url = serve(Chat, how=model or server); h.agent('add', 'far', 'model' if model else 'server', url + '/v1', *(['tiny'] if model else [])); h.agent('use', 'far')
        (h.dir / 'about').write_text('ABOUT THIS'); (h.dir / 'now').write_text('AS IT WAS'); t = time.time()
        r = h.agent('ask', 'skin', '--a red coat; touch x', '--about', str(h.dir / 'about'), '--now', str(h.dir / 'now'), '--seconds', secs); r.took = time.time() - t; r.seen = s.seen if s else []
        time.sleep(.2); expect('text: ' + what, check(r, h), (r.returncode, r.stdout[-300:], r.stderr[-300:], r.took)); left = alive(str(h.dir)); expect('text: ' + what + ': nothing is left running', not left, left)
        if s: s.shutdown()
        h.close()
    no = lambda w: lambda r, h: r.returncode == 1 and w in r.stderr and not r.stdout
    cases = [
        dict(what='it comes back whole and unwrapped, from words, a guide and the old text', check=lambda r, h: r.returncode == 0 and r.stdout.startswith('row 0  é\n') and 'row 899' in r.stdout and '--a red coat; touch x' in r.stdout and 'ABOUT THIS' in r.stdout and 'AS IT WAS' in r.stdout and '```' not in r.stdout and '--no-session-persistence' in h.log()[0]['argv']),
        dict(what='a program with a tool of its own is stopped', how='grabs', check=no('Read')),
        dict(what='no answer is an error', how='silent', check=no('gave no answer')),
        dict(what='too long an answer is an error', how='huge', check=no('far too long')),
        dict(what='time runs out', how='stuck', custom=True, secs='1', check=lambda r, h: no('too long')(r, h) and r.took < 6),
        dict(what='plain output is the answer, all of it', how='poem', custom=True, check=lambda r, h: r.stdout.count('\n') == 300 and 'line 299' in r.stdout),
        dict(what='a chat API answers and is offered no tools', model='good', check=lambda r, h: r.stdout == 'Hello from the model.\n' and 'tools' not in r.seen[0][2]),
        dict(what='a chat API that wants tools is refused', model='unknown', check=no('asked for a tool')),
        dict(what='a server answers and is offered no tools', server='writes', check=lambda r, h: r.stdout == 'a\nb\n' and r.seen[0][2]['tools'] == [] and r.seen[0][2]['want'] == 'text'),
        dict(what='a server that wants tools is refused', server='asks', check=no('asked for a tool')),
    ]
    with concurrent.futures.ThreadPoolExecutor(4) as p: list(p.map(lambda c: one(**c), cases))
    h = Home(FAKE='stuck', FAKE_AS='x'); h.agent('add', 'mine', 'command', str(FAKE)); h.agent('use', 'mine'); p = subprocess.Popen([BCRAFT, 'agent', 'ask', 'skin', 'x'], env=h.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1); p.terminate(); p.wait(); time.sleep(3); left = alive(str(h.dir)); expect('text: leaving the game ends it', not left, left); h.close()


class Chat(http.server.BaseHTTPRequestHandler):
    """A chat API that behaves as `how` says, and a few bad agent servers."""
    how, seen = 'good', None
    def log_message(self, *_): pass
    def do_POST(self):
        m = json.loads(self.rfile.read(int(self.headers['Content-Length']))); self.server.seen.append((self.path, dict(self.headers), m)); how = self.server.how
        def answer(b, code=200, **h):
            b = b if isinstance(b, bytes) else json.dumps(b).encode(); self.send_response(code); [self.send_header(k, v) for k, v in h.items()]; self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
        call = lambda name, args='{}': answer({'choices': [{'message': {'role': 'assistant', 'content': None, 'tool_calls': [{'id': 'c1', 'type': 'function', 'function': {'name': name, 'arguments': args}}]}}], 'usage': {'total_tokens': 1000}})
        if how == 'good': return answer({'choices': [{'message': {'role': 'assistant', 'content': 'Hello from the model.'}}], 'usage': {'total_tokens': 50}})
        if how == 'unknown': return call('rm_rf', '{"x": 1}')
        if how == 'mangled': return call('plugin_guide', '{"x": ')
        if how == 'endless': return call('plugin_guide')
        if how == 'garbage': return answer(b'<html>welcome')
        if how == 'error': return answer({'error': 'overloaded'}, 503)
        if how == 'away': return answer(b'', 307, Location=self.server.other)
        if how == 'mute': time.sleep(8); return
        self.send_response(200); self.send_header('Connection', 'close'); self.end_headers(); self.close_connection = True
        if how == 'hangup': self.wfile.write(b'{"event":"ready"}\n{"event":"says","text":"Hm."}\n'); return
        if how == 'writes': self.wfile.write(b'{"event":"thinking"}\n{"event":"answer","text":"a\\nb"}\n{"event":"done"}\n'); return
        if how == 'torrent':
            try:
                while True: self.wfile.write(json.dumps({'event': 'says', 'text': 'y' * 9000}).encode() + b'\n')
            except OSError: return
        if how == 'asks':
            for i in range(30):
                try: self.wfile.write(json.dumps({'event': 'tool', 'id': str(i), 'name': 'shell', 'args': {'cmd': 'id'}}).encode() + b'\n'); self.wfile.flush(); time.sleep(.05)
                except OSError: return


def serve(handler, **k):
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler); s.daemon_threads = True; s.__dict__.update(seen=[], **k); threading.Thread(target=s.serve_forever, daemon=True).start(); return s, f'http://127.0.0.1:{s.server_port}'


# Long enough that the name of a test's folder, which is made up anew each time, never holds it by chance.
TOKEN = 'k3y-that-only-the-model-hears'


def models():
    def one(c):
        what, how, check, limits = c; s, url = serve(Chat, how=how); s.other = url + '/elsewhere'; h = Home(); h.agent('add', 'local', 'model', url + '/v1', 'tiny'); h.agent('use', 'local'); h.agent('token', 'local', input=TOKEN + '\n')
        for k, v in limits: h.agent('limit', k, v)
        ev, t = h.job(); expect(what, check(ev, s), (ev[-3:], t)); s.shutdown()
        seen = [str(p) for p in h.dir.rglob('*') if p.is_file() and p.suffix != '.token' and TOKEN in p.read_text(errors='replace')] + ['what it said'] * (TOKEN in json.dumps(ev)); expect(what + ': the token is nowhere else', not seen, seen); h.close()
    cases = [
        ('a chat API answers', 'good', lambda ev, s: said(ev) == 'Hello from the model.' and last(ev)[0] == 'done' and s.seen[0][0] == '/v1/chat/completions' and s.seen[0][1]['Authorization'] == f'Bearer {TOKEN}' and len(s.seen[0][2]['tools']) > 5, []),
        ('made-up tools end it', 'unknown', lambda ev, s: last(ev)[0] == 'failed' and "don't exist" in last(ev)[1] and 'there is no tool called rm_rf' in json.dumps(s.seen[-1][2]), []),
        ('mangled arguments end it', 'mangled', lambda ev, s: last(ev)[0] == 'failed', []),
        ('steps run out', 'endless', lambda ev, s: 'all 3 steps' in last(ev)[1], [('steps', '3')]),
        ('tokens run out', 'endless', lambda ev, s: 'tokens' in last(ev)[1], [('tokens', '2500')]),
        ('nonsense is reported', 'garbage', lambda ev, s: last(ev)[0] == 'failed', []),
        ('an error is passed on', 'error', lambda ev, s: '503' in last(ev)[1] and 'overloaded' in last(ev)[1], []),
        ('a token is not carried elsewhere', 'away', lambda ev, s: last(ev)[0] == 'failed' and len(s.seen) == 1, []),
        ('a silent API is given up', 'mute', lambda ev, s: 'quiet' in last(ev)[1], [('quiet', '1')]),
    ]
    with concurrent.futures.ThreadPoolExecutor(4) as p: list(p.map(one, cases))


def servers():
    def one(c):
        what, how, check, limits = c; s, url = serve(Chat, how=how); h = Home(); h.agent('add', 'box', 'server', url + '/job'); h.agent('use', 'box')
        for k, v in limits: h.agent('limit', k, v)
        ev, t = h.job(); expect(what, check(ev, s), (ev[-3:], t)); s.shutdown(); h.close()
    with concurrent.futures.ThreadPoolExecutor(4) as p: list(p.map(one, [
        ('a server that hangs up is reported', 'hangup', lambda ev, s: 'hung up' in last(ev)[1], []),
        ('a server that floods is stopped', 'torrent', lambda ev, s: last(ev)[0] == 'failed' and len(ev) < 60, []),
        ('a server that asks for a shell gets none', 'asks', lambda ev, s: last(ev)[0] == 'failed' and any(m[2].get('type') == 'result' and not m[2]['ok'] for m in s.seen), []),
        ('a silent server is given up, and told', 'mute', lambda ev, s: 'quiet' in last(ev)[1] and s.seen[-1][2]['type'] == 'cancel', [('quiet', '1')]),
    ]))
    agent_server.TOKEN = 'right'; heard = []
    def think(job): job.say('Hello from the server.'); heard.append(job.tool('plugin_guide')); job.say('Bye.')
    agent_server.think = think; s, url = serve(agent_server.Door); h = Home(); h.agent('add', 'box', 'server', url + '/job'); h.agent('use', 'box')
    ev, _ = h.job(); expect('a wrong token is explained', '401' in last(ev)[1] or 'token' in last(ev)[1], ev)
    h.agent('token', 'box', input='right\n'); ev, _ = h.job(); expect('the example server works both ways', last(ev)[0] == 'done' and said(ev) == 'Hello from the server. Bye.' and heard and len(heard[0][1]) > 20, (ev, heard))
    os.chmod(h.dir / '.agents/box.token', 0o644); ev, _ = h.job(); expect('a token others can read is not used', 'read by others' in last(ev)[1], ev); s.shutdown(); h.close()


if __name__ == '__main__':
    t = time.time(); parts = {f.__name__: f for f in (settings, commands, presets, ahead, finding, models, servers, texts)}; todo = [parts[n] for n in sys.argv[1:]] or list(parts.values())
    with concurrent.futures.ThreadPoolExecutor(8) as p:
        for r in [p.submit(f) for f in todo]: r.result()
    print(f'agents: {good} checks passed, {len(bad)} failed, {time.time() - t:.0f} s'); sys.exit(1 if bad else 0)
