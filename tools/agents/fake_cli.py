#!/usr/bin/env python3
"""Stands in for an agent program in tests. FAKE says how it behaves; FAKE_AS which program it acts like."""
import json, os, subprocess, sys, time

how, like = os.environ.get('FAKE', 'good'), os.environ.get('FAKE_AS', os.path.basename(sys.argv[0]))
if sys.argv[1:] == ['--version']: print(os.environ.get('FAKE_VERSION', '99.0.0 (a fake)')); sys.exit()
say = lambda **k: print(json.dumps(k), flush=True)
arg = lambda n: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else None
# It may be started long before it is asked, and only what it was asked counts.
first = sys.stdin.readline() if like == 'claude' else ''
if like == 'claude' and not first: sys.exit()
if os.environ.get('FAKE_LOG'):
    with open(os.environ['FAKE_LOG'], 'a') as f: f.write(json.dumps({'argv': sys.argv[1:], 'claudecode': os.environ.get('CLAUDECODE'), 'cwd': os.getcwd(), 'holds': [os.readlink(f'/proc/self/fd/{n}') for n in os.listdir('/proc/self/fd') if os.path.exists(f'/proc/self/fd/{n}')]}) + '\n')

class Tools:
    """A small MCP client over the server its config names, as a real agent would be."""
    def __init__(self, path):
        c = json.load(open(path))['mcpServers']['bloodcraft']
        self.p = subprocess.Popen([c['command'], *c['args']], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={**os.environ, **c['env']}, text=True)
        self.n = 0; self.ask('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 'fake', 'version': '1'}})
        self.names = [t['name'] for t in self.ask('tools/list', {})['tools']]
    def ask(self, m, p):
        self.n += 1; self.p.stdin.write(json.dumps({'jsonrpc': '2.0', 'id': self.n, 'method': m, 'params': p}) + '\n'); self.p.stdin.flush()
        r = json.loads(self.p.stdout.readline()); return r.get('result') or {'content': [{'type': 'text', 'text': str(r.get('error'))}], 'isError': True}
    def use(self, name, /, **a): return self.ask('tools/call', {'name': name, 'arguments': a})

def claude():
    text = json.loads(first)['message']['content'][0]['text']
    if how in ('writes', 'grabs', 'silent', 'huge'):   # a job that only wants one text
        if '--allowedTools' in sys.argv or json.load(open(arg('--mcp-config')))['mcpServers'] or 'BLOODCRAFT_SOCKET' in os.environ: say(type='result', subtype='success', is_error=True, result='it was offered tools'); return
        say(type='system', subtype='init', session_id='s', tools=['Read'] if how == 'grabs' else [])
        body = {'silent': '', 'huge': 'z' * 200000}.get(how, 'Here it is:\n```\n' + '\n'.join('row %d  é' % i for i in range(900)) + '\n' + text + '\n```')
        say(type='assistant', message={'content': [{'type': 'text', 'text': 'Let me see.'}]}); say(type='result', subtype='success', is_error=False, total_cost_usd=0.02, result=body); return
    if how == 'lost' and '--resume' in sys.argv: say(type='result', subtype='error_during_execution', is_error=True, errors=['No conversation found with session ID: ' + arg('--resume')]); sys.exit(1)
    t = Tools(arg('--mcp-config')) if how != 'dumb' else None
    say(type='system', subtype='init', session_id=arg('--session-id') or arg('--resume'), tools=['mcp__bloodcraft__' + n for n in (t.names if t else ['run'])] + (['Bash'] if how == 'shell' else []))
    part = lambda *c: say(type='assistant', message={'content': list(c)})
    words = lambda s: {'type': 'text', 'text': s}
    def use(name, /, **a):
        part({'type': 'tool_use', 'id': 'x', 'name': 'mcp__bloodcraft__' + name, 'input': a}); r = t.use(name, **a)
        say(type='user', message={'content': [{'type': 'tool_result', 'content': r['content']}]}); return r
    if how == 'hang': part(words('Let me think.')); time.sleep(600)
    if how == 'flood':
        while True: part(words('x' * 100000 + str(time.time())))
    if how == 'dies': part(words('Starting.')); os._exit(9)
    if how == 'broke': say(type='result', subtype='error_max_budget_usd', is_error=True, total_cost_usd=0.5); sys.exit(1)
    if how == 'dumb': part(words('Hello from the fake.')); say(type='result', subtype='success', is_error=False, total_cost_usd=0.0, result='Hello from the fake.'); return
    if how in ('idle', 'deaf'):   # says it is done without having used anything, or after everything went wrong
        if how == 'deaf': part(words('Trying.')); use('no_such_tool'); use('crew_of', who='x')
        say(type='result', subtype='success', is_error=False, total_cost_usd=0.01, result='All done.'); return
    ask = text.rsplit('\n', 1)[-1].lower()
    part({'type': 'thinking', 'thinking': '...'}, words('On it.'))
    script(ask, use, text, lambda s: part(words(s)))
    say(type='result', subtype='success', is_error=False, total_cost_usd=0.01, result='All done.')

def script(ask, use, text, speak):
    """What the fake can do: enough to prove the whole way from words to blocks and back."""
    place = json.loads(next((l for l in text.splitlines() if l.startswith('{')), '{}'))
    if 'house' in ask:
        (x, y, z), (u, _, w) = place['sites']['7'].values(); m = (x + u) // 2
        use('run', commands=f'hollow {x} {y} {z} {u} {y+4} {w} ribplank\nfill {m} {y} {w} {m} {y+1} {w} air')
        speak('A house, right there.')
    elif 'sword' in ask:
        speak('Forging it.')
        bad = use('write_plugin', name='frost', source='namespace frost\npub fn on_event(e: sdk.Event) needs { sdk.Game } { oops }')
        if bad.get('isError'): speak('A mistake in it. Fixing.')
        good = '''namespace frost
pub fn on_event(e: sdk.Event) needs { sdk.Game } {
    if e.is("load") { sdk.run("defitem frost_sword color=9fdcff") }
}'''
        r = use('write_plugin', name='frost', source=good)
        speak('It works.' if not r.get('isError') else 'It still fails: ' + r['content'][0]['text'][:200])
        use('deliver', what='frost_sword', where='hand')
    elif 'slow' in ask:
        x, y, z = place['in_front']
        # Longer than any test waits for it to be stopped, or ending by itself would look the same.
        for i in range(600): use('run', commands=f'set {x} {y + i % 20} {z} ribplank'); time.sleep(.25)
    elif '`crew`' in ask: use('crew'); speak('Hello there.')
    else:
        use('look_around'); speak('I looked around.')

def lines():
    say(event='ready', session='s1'); say(event='says', text='Hello from lines.'); say(event='nonsense'); print('stray text'); say(event='done')

if like == 'claude': claude()
elif how == 'lines': lines()
elif how == 'text': data = sys.stdin.read(); print('I read %d letters.' % len(data)); print('Args: ' + ' | '.join(sys.argv[1:]))
elif how == 'poem': sys.stdin.read(); print('\n'.join('  line %d' % i for i in range(300)))
elif how == 'stuck': import signal; signal.signal(signal.SIGTERM, signal.SIG_IGN); subprocess.Popen(['sleep', '77.7']); time.sleep(77)
elif how == 'fail': print('cannot start: no key'); sys.exit(3)
