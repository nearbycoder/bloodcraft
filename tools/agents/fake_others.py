#!/usr/bin/env python3
"""Stands in for codex, pi, opencode or gemini, whichever name it is started by. It reads the settings we give that program the
way the program does, reaches the game's tools through them, keeps its talks, and speaks its language. FAKE says how it behaves:
good, cut (every tool call fails, as with Codex and a switched off code mode), hang, or broken (it can't even start)."""
import json, os, subprocess, sys, time
me, how, v = os.path.basename(sys.argv[0]), os.environ.get('FAKE', 'good'), sys.argv[1:]
if v == ['--version']: print({'codex': 'codex-cli ', 'opencode': 'opencode v'}.get(me, '') + os.environ.get('FAKE_VERSION', '99.0.0')); sys.exit()
say = lambda **k: print(json.dumps(k), flush=True)
after = lambda n: [v[i + 1] for i, x in enumerate(v) if x == n]
text = sys.stdin.read()
with open(os.environ['FAKE_LOG'], 'a') as f: f.write(json.dumps({'me': me, 'argv': v, 'input': text, 'path': os.environ['PATH']}) + '\n')
if how == 'broken': print('Failed to load extension'); print('  [boolean] [default: false]'); sys.exit(1)

def server():
    """The game's server as this program would find it, or nothing in a job for text."""
    if me == 'codex':
        import tomllib
        c = tomllib.loads('\n'.join(after('-c'))).get('mcp_servers', {}).get('bloodcraft'); return c and ([c['command'], *c['args']], c['env'])
    if me == 'pi':
        if '--no-tools' in v: return None
        c = json.load(open('.pi/mcp.json'))['mcpServers']['bloodcraft']; assert after('-e') == ['builtin:mcp'] and after('--tools') == ['mcp__bloodcraft__*']
        return [c['command'], *c['args']], c['env']
    if me == 'opencode': c = json.load(open('opencode.json'))['mcp']['servers'].get('bloodcraft'); return c and (c['command'], c['environment'])
    c = json.load(open('.gemini/settings.json'))['mcpServers'].get('bloodcraft'); return c and ([c['command'], *c['args']], c['env'])

# Codex's models only call tools from inside its code mode, so with that switched off none arrives.
shut = me == 'codex' and 'code_mode_host' in after('--disable')
past = {'codex': lambda: v[-2] if 'resume' in v else '', 'pi': lambda: (after('--session-id') or [''])[0], 'opencode': lambda: (after('--session') or [''])[0], 'gemini': lambda: (after('--resume') or [''])[0]}[me]()
new = {'codex': 'thread-1', 'pi': past, 'opencode': 'ses_1', 'gemini': 'gem-1'}[me]
talks = os.environ['FAKE_LOG'] + '.' + me; known = past and os.path.exists(talks) and past in open(talks).read()
open(talks, 'a').write((past or new) + '\n')
{'codex': lambda: (say(type='thread.started', thread_id=past or new), say(type='turn.started')), 'pi': lambda: (say(type='session', id=past), say(type='turn_start')), 'opencode': lambda: say(type='step_start', sessionID=past or new, part={}), 'gemini': lambda: say(type='init', session_id=past or new)}[me]()

def words(t):
    if me == 'codex': say(type='item.completed', item={'type': 'agent_message', 'text': t})
    if me == 'pi': say(type='message_end', message={'role': 'assistant', 'content': [{'type': 'text', 'text': t}]})
    if me == 'opencode': say(type='text', sessionID=past or new, part={'type': 'text', 'text': t})
    if me == 'gemini': say(type='message', role='assistant', content=t, delta=True)

def tool(name):
    called = {'codex': lambda: say(type='item.started', item={'type': 'mcp_tool_call', 'server': 'bloodcraft', 'tool': name}), 'pi': lambda: say(type='tool_execution_start', toolName='mcp__bloodcraft__' + name), 'opencode': lambda: say(type='tool_use', sessionID=past or new, part={'tool': 'bloodcraft_' + name}), 'gemini': lambda: say(type='tool_use', tool_name='mcp_bloodcraft_' + name)}[me]
    called()
    s = server()
    if how == 'cut' or shut: return
    p = subprocess.Popen(s[0], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env={'PATH': os.environ['PATH'], 'HOME': os.environ['HOME'], **s[1]}); n = 0
    for m, a in (('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': me, 'version': '1'}}), ('tools/call', {'name': name, 'arguments': {}})):
        n += 1; p.stdin.write(json.dumps({'jsonrpc': '2.0', 'id': n, 'method': m, 'params': a}) + '\n'); p.stdin.flush(); p.stdout.readline()
    p.stdin.close(); p.wait()

if how == 'hang': words('Let me think.'); subprocess.Popen(['sleep', '78.8']); time.sleep(600)
if shut: say(type='item.completed', item={'type': 'error', 'message': 'Code Mode is unavailable because code-mode host is disabled.'})
if not server(): words('```\n' + text + '\n```')
else:
    tool('crew' if '`crew`' in text else 'plugin_guide'); words(('I remember. ' if known else '') + f'Hello from {me}.')
{'codex': lambda: say(type='turn.completed', usage={}), 'pi': lambda: say(type='agent_settled', aborted=False), 'opencode': lambda: say(type='step_finish', sessionID=past or new, part={'cost': 0}), 'gemini': lambda: say(type='result', status='success')}[me]()
