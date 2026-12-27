#!/usr/bin/env python3
"""Stands in for Claude Code in tools/quick.py: every turn of its model takes exactly PACE seconds, and it writes down when
everything happened in PACE_LOG. Nothing is sent anywhere."""
import json, os, subprocess, sys, time

if sys.argv[1:] == ['--version']: print('99.0.0 (a stand-in)'); sys.exit()
PACE, LOG = float(os.environ.get('PACE', '1')), os.environ['PACE_LOG']


def mark(what, **k):
    with open(LOG, 'a') as f: f.write(json.dumps({'t': time.time(), 'what': what, **k}) + '\n')


mark('program')
say = lambda **k: print(json.dumps(k), flush=True)
arg = lambda n: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else None
part = lambda *c: say(type='assistant', message={'content': list(c)})


class Tools:
    def __init__(self):
        c = json.load(open(arg('--mcp-config')))['mcpServers']['bloodcraft']; self.n = 0
        self.p = subprocess.Popen([c['command'], *c['args']], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={**os.environ, **c['env']}, text=True)
        self.ask('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 'paced', 'version': '1'}})
        self.size = len(json.dumps(self.ask('tools/list', {})))
    def ask(self, m, p):
        self.n += 1; self.p.stdin.write(json.dumps({'jsonrpc': '2.0', 'id': self.n, 'method': m, 'params': p}) + '\n'); self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())['result']
    def use(self, name, **a):
        part({'type': 'tool_use', 'id': 'x', 'name': 'mcp__bloodcraft__' + name, 'input': a}); mark('tool', name=name); r = self.ask('tools/call', {'name': name, 'arguments': a}); mark('answer', name=name)
        say(type='user', message={'content': [{'type': 'tool_result', 'content': r['content']}]}); return r['content'][0].get('text', '')


tools = Tools(); mark('ready', tools=tools.size, mind=len(arg('--system-prompt') or ''))
say(type='system', subtype='init', session_id=arg('--session-id') or arg('--resume'), tools=['mcp__bloodcraft__run'])
for line in sys.stdin:
    text = json.loads(line)['message']['content'][0]['text']; mark('asked', words=len(text), tools=tools.size, mind=len(arg('--system-prompt') or '')); ask = text.rsplit('\n', 1)[-1]
    think = lambda: (time.sleep(PACE), mark('thought'))
    place = json.loads(next(l for l in text.splitlines() if l.startswith('{')))
    think(); part({'type': 'text', 'text': 'On it.'})
    if 'do:' in ask: jobs = ask.split('do:', 1)[1].strip().replace(';', '\n')
    else:
        (x, y, z), (u, _, w) = place['sites']['7'].values(); jobs = f'hollow {x} {y} {z} {u} {y + 4} {w} ribplank\nfill {(x + u) // 2} {y} {w} {(x + u) // 2} {y + 1} {w} air'
    tools.use('run', commands=jobs)
    think(); tools.use('wait_built'); think()
    part({'type': 'text', 'text': 'There it is.'}); mark('done'); say(type='result', subtype='success', is_error=False, total_cost_usd=0.0, result='There it is.')
