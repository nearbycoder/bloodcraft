#!/usr/bin/env python3
"""Companions and /make from the first key to the last block, with a fake agent: nothing is spent and nothing leaves this computer.

    tools/crew_test.py [here] [abroad] [own]     `here` plays at the host's own keyboard, the others from another client against `--server`"""
import concurrent.futures, json, os, re, shutil, signal, socket, subprocess, sys, threading, time
from pathlib import Path
os.environ['BLOODCRAFT_ONLY_PATH'] = '1'    # never the real agent of whoever runs this: it is signed in and costs money
ROOT = Path(__file__).resolve().parent.parent
# With BLOODCRAFT_SERVER=PROGRAM the server is that one, such as .build/bloodcraft-server.
WHICH = [str(ROOT / os.environ['BLOODCRAFT_SERVER']), '--mode', 'creative', '--agent', 'on'] if 'BLOODCRAFT_SERVER' in os.environ else [str(ROOT / '.build/bloodcraft'), '--server', '--fresh', '--creative']
sys.path.insert(0, str(ROOT / 'tools')); sys.dont_write_bytecode = True
from play import Game
bad, good, lock = [], 0, threading.Lock()


def expect(what, ok, more=''):
    global good
    with lock:
        if ok: good += 1
        else: bad.append(what); print(f'FAIL {what}: {str(more)[-900:]}', flush=True)
    return ok


def until(f, secs=60, step=.2):
    """Ends as soon as it is true, so a long limit costs nothing when all is well. A short one fails on a busy machine."""
    end = time.time() + secs
    while time.time() < end:
        r = f()
        if r: return r
        time.sleep(step)
    return f()


def fakes(name):
    """A folder with a `claude` that is the fake, for a game's PATH."""
    d = ROOT / f'.build/play/{name}-bin'; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True); (d / 'claude').symlink_to(ROOT / 'tools/agents/fake_cli.py')
    return {'PATH': f'{d}:/usr/bin:/bin', 'FAKE': 'good', 'FAKE_LOG': str(d / 'log')}


# Someone who has no agent, not even in a home of theirs.
NOBODY = {'PATH': '/usr/bin:/bin', 'HOME': str(ROOT / '.build/play/nobody')}


def say(g, line): g.do('tap /', 'type ' + line, 'tap enter', 'tap escape') if not line.startswith(('@', 'make ', '/make ')) else g.do('tap /', 'type ' + line, 'tap enter')
heard = lambda g: g.cmd('heard')
count = lambda g, box, block: g.cmd(f'region {box}').count(block)


def here():
    env = fakes('crew-here'); fakes_log = env['FAKE_LOG']
    g = Game('crew-here', '--creative', '--hidden', '290', size='640,360', env=env)
    try:
        g.cmd('time 0.3')
        say(g, '/make a house in front of me'); expect('make begins at once and says so', until(lambda: 'maker: On it.' in heard(g)), heard(g))
        who = until(lambda: re.search(r'between (-?\d+ \d+ -?\d+) and (-?\d+ \d+ -?\d+)', g.cmd('companion maker')), 60); expect('its body has a plan', who, g.cmd('companion maker'))
        box = who.group(1) + ' ' + who.group(2) if who else '0 1 0 1 2 1'
        expect('and finishes', until(lambda: 'Done.' in heard(g) and ', building ' not in g.cmd('companion maker'), 40), g.cmd('companion maker') + heard(g))
        r = g.cmd(f'region {box}'); expect('the house stands', 'ribplank' in r, r)
        g.do('shot house')
        say(g, 'make undo'); expect('one word takes it back', until(lambda: 'ribplank' not in g.cmd(f'region {box}'), 60), g.cmd(f'region {box}'))
        say(g, 'make a frost sword that slows what it hits'); expect('an error on the way is fixed', until(lambda: 'It works.' in heard(g), 60), heard(g) + g.cmd('plugins'))
        expect('the sword is in hand', until(lambda: 'frost_sword' in g.cmd('query player') or 'frost sword' in g.cmd('unit') , 60), g.cmd('query player'))
        say(g, 'make something slow'); until(lambda: 'building' in g.cmd('companion maker') or 'planning' in g.cmd('companion maker'), 60); say(g, 'make stop')
        expect('stop is quick', until(lambda: 'maker stopped.' in heard(g), 6), heard(g)); expect('and nothing is left running', until(lambda: not os.popen("pgrep -f 'crew-here/.agents'").read().strip(), 60), os.popen("pgrep -af 'crew-here/.agents'").read())
        say(g, '@ivo follow me'); expect('a plain order needs no agent', until(lambda: 'ivo: Right behind you.' in heard(g), 60), heard(g))
        g.cmd('fill ~-2 ~ ~-6 ~2 ~2 ~-6 bonebrick'); thought = len(Path(fakes_log).read_text()); say(g, '@ivo move this wall 2 to the right')
        expect('a wall moves on a word', until(lambda: 'ivo: Moved.' in heard(g), 60), heard(g)); say(g, '/make remove this wall'); expect('and is gone on another', until(lambda: 'bonebrick' not in g.cmd('region ~-4 ~ ~-6 ~4 ~2 ~-6'), 60), g.cmd('region ~-4 ~ ~-6 ~4 ~2 ~-6'))
        expect('without asking anyone', len(Path(fakes_log).read_text()) == thought)
        say(g, '@ivo look around'); expect('a companion answers in chat', until(lambda: 'ivo: I looked around.' in heard(g), 60), heard(g))
        expect('its program is ready for the next request', until(lambda: os.popen("pgrep -f 'crew-here/.agents/ivo.ahead'").read().strip(), 20))
        # Counted before it is said: a quick agent has started by the time the keys are typed.
        ran = lambda: [json.loads(l) for l in Path(fakes_log).read_text().splitlines()]; n = len(ran())
        say(g, '@ivo,sana look around'); expect('two at once', until(lambda: 'sana: I looked around.' in heard(g) and len(ran()) >= n + 2, 60), heard(g)); g.do('shot two')
        n = len(ran()); say(g, '@sana --dangerously-skip-permissions look around'); expect('it thinks about that too', until(lambda: len(ran()) > n or 'dangerously' in heard(g), 60)); time.sleep(1)
        expect("a request can't become an option", not any('dangerously' in w for r in ran() for w in r['argv']), ran()[-1])
        expect('an agent inherits no socket and no graphics', not any(re.search(r'socket|/dev/(dri|nvidia)|\.sock', h) for r in ran() for h in r['holds']), ran()[-1])
        for l in ('make a house', '@ivo hello', 'agent add evil command rm', 'agent use evil'): r = g.cmd(l); expect(f'tools can\'t say `{l}`', r.startswith('error'), r)
        expect('settings are untouched', not (Path(g.home) / '.agents/agents.json').exists())
        log = until(lambda: (Path(g.home) / 'worlds/home.made.log').exists() and (Path(g.home) / 'worlds/home.made.log').read_text(), 60) or ''; expect('it is written down who made what', 'through maker: asked: a frost sword' in log, log)
        expect('nothing said aloud was an error', 'error' not in heard(g).lower(), heard(g))
    finally: g.quit()
    expect('and none outlives the game', until(lambda: not os.popen("pgrep -f 'crew-here/.agents'").read().strip(), 10), os.popen("pgrep -af 'crew-here/.agents'").read())



class Server:
    """A world with no window and nobody at it, as `bloodcraft --server` runs it. `cmd` is its own console."""
    def __init__(self, name, port, env=None):
        self.home = ROOT / f'.build/play/{name}'; shutil.rmtree(self.home, ignore_errors=True); (self.home / 'plugins').mkdir(parents=True); self.sock = f'/tmp/bcqa-{os.getpid()}-{name}.sock'
        for d in ('sdk', 'docs'): (self.home / d).symlink_to(ROOT / d)
        self.p = subprocess.Popen([*WHICH, '--bind', '127.0.0.1', '--port', str(port)], cwd=ROOT, stdout=open(self.home / 'log', 'ab'), stderr=subprocess.STDOUT, env={**os.environ, 'BLOODCRAFT_HOME': str(self.home), 'BLOODCRAFT_SOCKET': self.sock, **(env or {})})
        if not until(lambda: self.cmd('who').startswith('ok'), 40): raise SystemExit(f'the server never answered ({self.cmd("who")}): ' + (self.home / 'log').read_text())
    def cmd(self, line):
        s = socket.socket(socket.AF_UNIX); s.settimeout(60)
        try: s.connect(self.sock); s.sendall(line.encode()); s.shutdown(socket.SHUT_WR); return b''.join(iter(lambda: s.recv(65536), b'')).decode()
        except OSError as e: return str(e)
        finally: s.close()
    def close(self): self.p.terminate(); self.p.wait(60)


class Abroad:
    """A server with players who joined it from elsewhere: ada, whom it makes an admin, and whoever else is named."""
    def __init__(self, name, *who, hers=True, its=False):
        """`hers`: ada has an agent. `its`: the server has one."""
        with socket.socket() as q: q.bind(('127.0.0.1', 0)); port = q.getsockname()[1]
        self.pool = concurrent.futures.ThreadPoolExecutor(4); self.name, self.srv, self.at = name, Server(f'crew-{name}', port, fakes(f'{name}-srv') if its else {'PATH': '/usr/bin:/bin'}), {}
        def join(n): self.at[n] = Game(f'{name}-{n}', '--join', f'127.0.0.1:{port}', '--name', n, '--hidden', '290', size='480,270', env=fakes(f'{name}-{n}') if hers else NOBODY)
        try:
            # A game dies with the thread that started it (`with_us` in play.py), so these live until `close`.
            list(self.pool.map(join, ('ada', *who)))
        except BaseException: self.close(); raise
        self.srv.cmd('role ada admin'); expect('ada is an admin', until(lambda: 'admin' in self.srv.cmd('roles'), 60), self.srv.cmd('roles'))
    def agent_gone(self): return not os.popen(f"pgrep -f '{self.name}-ada/.agents'").read().strip()
    def close(self):
        for g in self.at.values(): g.quit()
        self.srv.close()
        self.pool.shutdown()


def abroad():
    a = Abroad('far', 'gwen')
    try:
        for job in (far, forge, rank): t = time.time(); job(a); print(f'crew: {job.__name__} took {time.time() - t:.0f} s', flush=True)
    finally: a.close()


def far(a):
    """An admin on another machine has a house made; an operator and a guest can't."""
    srv, ada, gwen = a.srv, a.at['ada'], a.at['gwen']
    for role in ('guest', 'operator'):
        if role == 'operator': srv.cmd('role gwen operator'); expect('gwen is an operator', until(lambda: 'operator' in srv.cmd('roles'), 60), srv.cmd('roles'))
        for line in ('/make a house in front of me', '@ivo build a house'):
            n = heard(gwen).count('only admins can'); say(gwen, line); expect(f'{role} may not: {line}', until(lambda: heard(gwen).count('only admins can') > n, 60), heard(gwen))
        expect(f'and nothing was started for the {role}', not os.path.exists(f'{ROOT}/.build/play/far-gwen-bin/log'))
    expect('nobody was called', srv.cmd('companion').startswith('ok nobody'), srv.cmd('companion'))
    say(ada, '/make a house in front of me'); who = until(lambda: re.search(r'between (-?\d+ \d+ -?\d+) and (-?\d+ \d+ -?\d+)', srv.cmd('companion maker')), 60); expect('the admin\'s house is planned on the server', who, srv.cmd('companion') + heard(ada))
    box = who.group(1) + ' ' + who.group(2) if who else '0 1 0 1 2 1'; corner = ' '.join(box.split()[:3])
    expect('and stands for everybody', until(lambda: 'Done.' in heard(ada) and 'ribplank' in srv.cmd(f'region {box}') and 'ribplank' in gwen.cmd(f'here get {corner}'), 45), srv.cmd('companion maker') + heard(ada) + gwen.cmd(f'here get {corner}'))
    say(ada, 'make undo'); expect('one word takes it back', until(lambda: 'ribplank' not in srv.cmd(f'region {box}'), 60), srv.cmd(f'region {box}'))


def forge(a):
    """An admin on another machine has a weapon made: written, mended, built by the server, in hand, and gone again with one word."""
    srv, ada, gwen = a.srv, a.at['ada'], a.at['gwen']
    done = heard(ada).count('Done.'); say(ada, '/make a frost sword that slows what it hits'); expect('a weapon is written, mended and built on the server', until(lambda: 'It works.' in heard(ada), 100), heard(ada) + srv.cmd('plugins'))
    expect('it is in the admin\'s hand', until(lambda: 'frost_sword' in ada.cmd('query player'), 60), ada.cmd('query player')); expect('everybody has the new thing without joining again', until(lambda: 'frost_sword' in gwen.cmd('here items'), 60), gwen.cmd('here items')[-300:])
    log = lambda: (srv.home / 'worlds/home.made.log').read_text() if (srv.home / 'worlds/home.made.log').exists() else ''; expect('the server knows who made what', until(lambda: 'ada' in log() and 'frost' in log(), 60), log())
    until(lambda: heard(ada).count('Done.') > done, 60); say(ada, 'make undo'); expect('undo takes a plugin back too', until(lambda: 'frost' not in srv.cmd('plugins'), 60), srv.cmd('plugins') + heard(ada))


def rank(a):
    """A job ends with the right to have it, and with its player."""
    srv, ada = a.srv, a.at['ada']
    say(ada, '/make something slow'); expect('a slow job begins', until(lambda: 'something slow' in srv.cmd('companion'), 60), srv.cmd('companion'))
    srv.cmd('role ada guest'); expect('losing the role stops it', until(lambda: 'something slow' not in srv.cmd('companion'), 60), srv.cmd('companion')); expect('and the agent is gone', until(a.agent_gone, 60))
    n = len(heard(ada)); srv.cmd('role ada admin'); say(ada, '/make something slow'); expect('a new job begins', until(lambda: 'something slow' in srv.cmd('companion'), 60), srv.cmd('companion') + heard(ada)[n:])
    a.at.pop('ada').quit(); expect('leaving ends it cleanly', until(lambda: 'maker' not in srv.cmd('companion') and a.agent_gone(), 60), srv.cmd('companion'))


def own():
    """The server's own agent, for admins who have none: only when its owner allows it, and only up to a sum."""
    a = Abroad('own', hers=False, its=True)
    try:
        srv, ada = a.srv, a.at['ada']; srv.cmd('rule serveragent off')
        say(ada, '/make a house in front of me'); expect('without an agent it says how to get one', until(lambda: 'Nobody is set up to think for you' in heard(ada), 60), heard(ada))
        expect('an admin can\'t allow it', 'error' in ada.cmd('rule serveragent on') and 'off' in srv.cmd('rule serveragent'), srv.cmd('rule serveragent'))
        srv.cmd('rule serveragent on'); until(lambda: 'on' in ada.cmd('here rule serveragent'), 60); say(ada, '/make a house in front of me')
        expect('the server\'s agent builds it', until(lambda: 'Done.' in heard(ada) and 'A house, right there.' in heard(ada), 50), srv.cmd('companion') + heard(ada))
        srv.cmd('role ada guest'); say(ada, '/make a house'); expect('a guest may not', until(lambda: 'only admins can' in heard(ada), 60), heard(ada)); srv.cmd('role ada admin')
        paid = srv.home / '.agents/spent.json'; expect('what it cost is written down', until(lambda: paid.exists() and '0.01' in paid.read_text(), 60), paid.exists() and paid.read_text()); expect('where only its owner can read it', paid.exists() and paid.stat().st_mode & 0o77 == 0)
        subprocess.run([ROOT / '.build/bcraft', 'agent', 'limit', 'day', '1'], env={**os.environ, 'PATH': f"{ROOT / '.build/play/own-srv-bin'}:/usr/bin:/bin", 'BLOODCRAFT_HOME': str(srv.home)}, capture_output=True)    # with the server's own fake, never an agent of this computer
        say(ada, '/make something slow'); expect('a slow job begins', until(lambda: 'maker' in srv.cmd('companion') and 'something slow' in srv.cmd('companion'), 60), srv.cmd('companion') + heard(ada))
        say(ada, '/make a lamp'); expect('and the day\'s limit counts what is running', until(lambda: 'allows for today' in heard(ada), 60), heard(ada))
        srv.cmd('rule serveragent off'); expect('switching it off stops it', until(lambda: not os.popen("pgrep -f 'crew-own/.agents'").read().strip(), 60), os.popen("pgrep -af 'crew-own/.agents'").read())
    finally: a.close()


def ended(*_):
    # Out of time: no game may outlive its test.
    subprocess.run(['pkill', '-P', str(os.getpid())]); os._exit(1)


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, ended); t = time.time(); parts = {f.__name__: f for f in (here, abroad, own)}; todo = [parts[n] for n in sys.argv[1:]] or list(parts.values())
    # Three hidden games at most: two abroad, and one of the others beside them.
    def rest():
        for f in todo:
            if f is not abroad: f()
    with concurrent.futures.ThreadPoolExecutor(2) as p:
        for r in [p.submit(f) for f in ([abroad] if abroad in todo else []) + [rest]]: r.result()
    print(f'crew: {good} checks passed, {len(bad)} failed, {time.time() - t:.0f} s'); sys.exit(1 if bad else 0)
