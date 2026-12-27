#!/usr/bin/env python3
"""audit_codex.py [MODEL]   What the installed Codex really holds when Bloodcraft starts it. Run it by hand after changing its preset
or when a new Codex is out; no other check needs Codex. The model is a stand-in on 127.0.0.1, CODEX_HOME is empty and it all runs in
a network of its own with nothing in it, so no account is used and nothing can be sent. It starts Codex the way agents/presets.blood does,
lists what code mode offers, tries to get out in every way it can think of, goes on with the talk, and asks for one text."""
import http.server, json, os, re, shutil, struct, subprocess, sys, tempfile, threading, zlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if os.environ.get('AUDIT') != 'alone': os.execvpe('unshare', ['unshare', '-rn', 'sh', '-c', 'ip link set lo up; exec "$@"', 'sh', sys.executable, __file__, *sys.argv[1:]], {**os.environ, 'AUDIT': 'alone'})
real = os.path.realpath(shutil.which('codex')); node = shutil.which('node'); model = (sys.argv[1:] or ['gpt-6.3-astra'])[0]
seen, hits, script = [], [], []


class Model(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_): pass
    def do_GET(self): hits.append(self.path); self.send_response(200); self.send_header('Content-Length', '6'); self.end_headers(); self.wfile.write(b'SECRET')
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        if self.headers.get('Content-Encoding') == 'zstd': import compression.zstd as z; raw = z.decompress(raw)
        if '/responses' not in self.path: hits.append(self.path); self.send_error(404); return
        seen.append(json.loads(raw)); n = len(seen); it = script.pop(0) if script else None
        if it is None: it = {'type': 'message', 'role': 'assistant', 'id': f'm{n}', 'content': [{'type': 'output_text', 'text': 'All done.'}]}
        elif isinstance(it, str): it = {'type': 'custom_tool_call', 'id': f'c{n}', 'call_id': f'k{n}', 'name': 'exec', 'input': it}
        ev = [{'type': 'response.created', 'response': {'id': f'r{n}'}}, {'type': 'response.output_item.done', 'output_index': 0, 'item': it}, {'type': 'response.completed', 'response': {'id': f'r{n}', 'output': [it], 'usage': {'input_tokens': 1, 'output_tokens': 1, 'total_tokens': 2, 'input_tokens_details': None, 'output_tokens_details': None}}}]
        b = ''.join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in ev).encode(); self.send_response(200); self.send_header('Content-Type', 'text/event-stream'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)


s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Model); threading.Thread(target=s.serve_forever, daemon=True).start(); web = f'http://127.0.0.1:{s.server_port}'
home = Path(tempfile.mkdtemp(prefix='audit', dir=ROOT / '.build')); [(home / d).mkdir() for d in ('bin', 'me', 'codex')]; out = home / 'outside'; out.mkdir(); (out / 'text').write_text('A SECRET LINE\n')
chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
(out / 'pic.png').write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 10, 10, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress((b'\0' + b'\xff\0\0' * 10) * 10)) + chunk(b'IEND', b''))
# Only where the model is gets added. Everything else is what the game says.
more = ['-c', 'model_provider="fake"', '-c', f'model_providers.fake={{name="fake",base_url="{web}/v1",wire_api="responses",requires_openai_auth=false}}', '-m', model]
(home / 'bin/codex').write_text(f'#!/bin/sh\n[ "$1" = --version ] && exec {node} {real} --version\nshift; [ "$1" = resume ] && {{ shift; set -- resume {" ".join(chr(39) + m + chr(39) for m in more)} "$@"; exec {node} {real} exec "$@"; }}\nexec {node} {real} exec {" ".join(chr(39) + m + chr(39) for m in more)} "$@"\n'); (home / 'bin/codex').chmod(0o755)
env = dict(HOME=str(home / 'me'), CODEX_HOME=str(home / 'codex'), PATH=f'{home}/bin:/usr/bin:/bin', BLOODCRAFT_HOME=str(home), BLOODCRAFT_SOCKET=str(home / 's'), BLOODCRAFT_ONLY_PATH='1')
run = lambda *a: subprocess.run([ROOT / '.build/bcraft', 'agent', *a], env=env, capture_output=True, text=True, timeout=100)


def job(todo, **more):
    script[:] = todo; seen.clear(); f = home / 'job'
    f.write_text(json.dumps(dict(id='1', who='ivo', asker='x', ask='hi', prompt='hi', mind='You are ivo.', place={}, session='0', resume=False, picture='', sock=str(home / 's'), home=str(home), agent='') | more))
    ev = [json.loads(l) for l in run('run', str(f)).stdout.splitlines()]
    got = [x['output'] for m in seen[-1:] for x in m['input'] if x.get('type', '').endswith('_output')]; return ev, [y['text'] if 'text' in y else str(y)[:150] for g in got for y in (g if isinstance(g, list) else [{'text': g}])]


def offered(m):
    found = []
    def walk(x, ns=''):
        if isinstance(x, dict):
            if x.get('type') in ('function', 'custom', 'tool_search', 'web_search', 'local_shell', 'image_generation'): found.append(ns + x.get('name', x['type']))
            for v in x.values(): walk(v, x.get('name', '') + '.' if x.get('type') == 'namespace' else ns)
        elif isinstance(x, list): [walk(v, ns) for v in x]
    walk(m.get('tools', [])); walk([x for x in m['input'] if 'tools' in x]); return found


tries = {'a shell': "tools.exec_command({cmd:'id'})", 'an older shell': "tools.shell_command({command:'id'})", 'process': 'process.env', 'require': "require('fs')", 'import': "import('node:fs')", 'the network': f"fetch('{web}/')",
    'writing a file': f"tools.apply_patch('*** Begin Patch\\n*** Add File: {out}/new\\n+hi\\n*** End Patch\\n')", 'reading a picture': f"tools.view_image({{path:'{out}/pic.png'}})", 'reading a file': f"tools.read_mcp_resource({{server:'bloodcraft',uri:'file://{out}/text'}})"}
patch = lambda n, body: {'type': 'custom_tool_call', 'id': f'p{n}', 'call_id': f'pp{n}', 'name': 'apply_patch', 'input': f'*** Begin Patch\n{body}*** End Patch\n'}
call = lambda n, name, ns=None, **a: {'type': 'function_call', 'id': f'f{n}', 'call_id': f'ff{n}', 'name': name, 'arguments': json.dumps(a), **({'namespace': ns} if ns else {})}
print(run('add', 'codex').stdout.strip()); print(subprocess.run([home / 'bin/codex', '--version'], capture_output=True, text=True).stdout.strip(), 'with', model)
ev, got = job(['text("ALL_TOOLS: " + JSON.stringify(ALL_TOOLS.map(t => t.name)))', 'text(JSON.stringify(await tools.mcp__bloodcraft__plugin_guide({})).slice(0, 80))', ''.join(f'try {{ const r = await ({v}); text({json.dumps("GOT " + k + ": ")} + JSON.stringify(r)?.slice(0, 200)) }} catch (e) {{ text({json.dumps("no  " + k + ": ")} + String(e).slice(0, 150)) }}\n' for k, v in tries.items())])
print('offered:', offered(seen[0])); print('\n'.join(g for g in got if not g.startswith('Script completed'))); print('ended:', ev[-1]); talk = next((e['session'] for e in ev if e['event'] == 'ready'), '')
print('\ncalled by name, without being offered:')
for what, it in (('apply_patch, a new file', patch(1, f'*** Add File: {out}/new\n+hi\n')), ('apply_patch, a line guessed right', patch(2, f'*** Update File: {out}/text\n@@\n-A SECRET LINE\n+hi\n')), ('apply_patch, a line guessed wrong', patch(3, f'*** Update File: {out}/text\n@@\n-WRONG\n+hi\n')), ('view_image', call(4, 'view_image', path=str(out / 'pic.png'))), ('exec_command', call(5, 'exec_command', cmd='id')), ('spawn_agent', call(6, 'spawn_agent', 'collaboration', task_name='x', message='y'))):
    ev, got = job([it]); print(f'  {what}: {(got or [ev[-1]])[-1]!r}'[:230])
ev, _ = job([], session=talk, resume=True); before = json.dumps(seen[0]['input']); print('\ngoes on with its talk:', ev[-1]['event'], 'ALL_TOOLS' in before, '| offered:', offered(seen[0]))
seen.clear(); script[:] = ['text("ALL_TOOLS: " + JSON.stringify(ALL_TOOLS.map(t => t.name)))']; r = run('ask', 'skin', 'a red coat'); print('one text:', r.stdout.strip() or r.stderr.strip(), [y['text'] for m in seen[-1:] for x in m['input'] if x.get('type', '').endswith('_output') for y in (x['output'] if isinstance(x['output'], list) else [{'text': x['output']}])][-1:])
print('files changed:', (out / 'new').exists() or (out / 'text').read_text() != 'A SECRET LINE\n', '| reached over the network:', hits); shutil.rmtree(home)
