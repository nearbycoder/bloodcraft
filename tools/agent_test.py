#!/usr/bin/env python3
"""Drives `bcraft agent` with fakes of all three kinds, good and hostile, and holds it to docs/AGENTS.md. Spends nothing."""
import concurrent.futures, http.server, json, os, shutil, stat, subprocess, sys, tempfile, threading, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'examples/agents')); sys.dont_write_bytecode = True
import agent_server
BCRAFT, FAKE = ROOT / '.build/bcraft', ROOT / 'tools/agents/fake_cli.py'
bad, good, lock = [], 0, threading.Lock()


def expect(what, ok, more=''):
    global good
    with lock:
        if ok: good += 1
        else: bad.append(what); print(f'FAIL {what}: {str(more)[:600]}')
    return ok


class Home:
    """A game folder of its own, with a `claude` that is the fake."""
    def __init__(self, **env):
        self.dir = Path(tempfile.mkdtemp(prefix='ag', dir=ROOT / '.build')); (self.dir / 'bin').mkdir()
        (self.dir / 'bin/claude').symlink_to(FAKE)
        self.env = {**os.environ, 'BLOODCRAFT_HOME': str(self.dir), 'BLOODCRAFT_SOCKET': str(self.dir / 's'), 'PATH': f'{self.dir}/bin:/usr/bin:/bin', 'FAKE_LOG': str(self.dir / 'log'), 'CLAUDECODE': '1', **env}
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
    h.close(); h = Home(PATH='/nowhere'); ev, _ = h.job(); expect('nobody set up is explained', last(ev)[0] == 'failed' and 'Nobody is set up' in last(ev)[1], ev); h.close()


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


def models():
    def one(c):
        what, how, check, limits = c; s, url = serve(Chat, how=how); s.other = url + '/elsewhere'; h = Home(); h.agent('add', 'local', 'model', url + '/v1', 'tiny'); h.agent('use', 'local'); h.agent('token', 'local', input='k3y\n')
        for k, v in limits: h.agent('limit', k, v)
        ev, t = h.job(); expect(what, check(ev, s), (ev[-3:], t)); s.shutdown()
        everything = ''.join(p.read_text(errors='replace') for p in h.dir.rglob('*') if p.is_file() and p.suffix != '.token'); expect(what + ': the token is nowhere else', 'k3y' not in everything + json.dumps(ev)); h.close()
    cases = [
        ('a chat API answers', 'good', lambda ev, s: said(ev) == 'Hello from the model.' and last(ev)[0] == 'done' and s.seen[0][0] == '/v1/chat/completions' and s.seen[0][1]['Authorization'] == 'Bearer k3y' and len(s.seen[0][2]['tools']) > 5, []),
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
    t = time.time(); parts = {f.__name__: f for f in (settings, commands, models, servers, texts)}; todo = [parts[n] for n in sys.argv[1:]] or list(parts.values())
    with concurrent.futures.ThreadPoolExecutor(5) as p:
        for r in [p.submit(f) for f in todo]: r.result()
    print(f'agents: {good} checks passed, {len(bad)} failed, {time.time() - t:.0f} s'); sys.exit(1 if bad else 0)
