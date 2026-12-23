#!/usr/bin/env python3
"""audit_ahead.py [claude|codex]   What the installed Claude Code and Codex do when Bloodcraft starts them before there is anything to
ask, and how much sooner their model is asked then. Run it by hand when a new one is out; no other check needs them. The model is a
stand-in on 127.0.0.1, home and settings are empty, the key is made up and it all runs in a network of its own with nothing in it,
so no account is used and nothing can be sent. A program that asks its model for anything while it waits must lose `ahead` in
agents/presets.blood."""
import http.server, json, os, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if os.environ.get('AUDIT') != 'alone': os.execvpe('unshare', ['unshare', '-rn', 'sh', '-c', 'ip link set lo up; exec "$@"', 'sh', sys.executable, __file__, *sys.argv[1:]], {**os.environ, 'AUDIT': 'alone'})
if subprocess.run(['curl', '-m', '2', '-s', 'https://1.1.1.1'], capture_output=True).returncode == 0: sys.exit('there is a way out of here; not starting anything')
hits = []


class Model(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_): pass
    def do_GET(self): hits.append((time.time(), 'GET ' + self.path, {})); self.send_error(404)
    do_HEAD = do_GET
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        if self.headers.get('Content-Encoding') == 'zstd': import compression.zstd as z; raw = z.decompress(raw)
        q = json.loads(raw or b'{}'); hits.append((time.time(), 'POST ' + self.path, q)); it = {'type': 'message', 'role': 'assistant', 'id': 'm', 'content': [{'type': 'output_text', 'text': 'Done.'}]}
        if '/messages' in self.path: ev = [dict(type='message_start', message={'id': 'm', 'type': 'message', 'role': 'assistant', 'model': q.get('model'), 'content': [], 'stop_reason': None, 'stop_sequence': None, 'usage': {'input_tokens': 1, 'output_tokens': 1}}), dict(type='content_block_start', index=0, content_block={'type': 'text', 'text': ''}), dict(type='content_block_delta', index=0, delta={'type': 'text_delta', 'text': 'Done.'}), dict(type='content_block_stop', index=0), dict(type='message_delta', delta={'stop_reason': 'end_turn', 'stop_sequence': None}, usage={'output_tokens': 1}), dict(type='message_stop')]
        elif '/responses' in self.path: ev = [dict(type='response.created', response={'id': 'r'}), dict(type='response.output_item.done', output_index=0, item=it), dict(type='response.completed', response={'id': 'r', 'output': [it], 'usage': {'input_tokens': 1, 'output_tokens': 1, 'total_tokens': 2, 'input_tokens_details': None, 'output_tokens_details': None}})]
        else: self.send_error(404); return
        b = ''.join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in ev).encode(); self.send_response(200); self.send_header('Content-Type', 'text/event-stream'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)


def audit(me):
    home = Path(tempfile.mkdtemp(prefix='audit', dir=ROOT / '.build')); [(home / d).mkdir() for d in ('bin', 'me', 'codex', 'claude')]; (home / '.agents').mkdir(mode=0o700); real = os.path.realpath(shutil.which(me)); node = shutil.which('node')
    # Only where the model is gets added. Everything else is what the game says.
    more = ' '.join(f"'{m}'" for m in ['-c', 'model_provider="fake"', '-c', f'model_providers.fake={{name="fake",base_url="{web}/v1",wire_api="responses",requires_openai_auth=false}}', '-m', 'gpt-6.3-astra'])
    (home / 'bin' / me).write_text(f'#!/bin/sh\nexec {real} "$@"\n' if me == 'claude' else f'#!/bin/sh\n[ "$1" = --version ] && exec {node} {real} --version\nshift; [ "$1" = resume ] && {{ shift; exec {node} {real} exec resume {more} "$@"; }}\nexec {node} {real} exec {more} "$@"\n'); (home / 'bin' / me).chmod(0o755)
    env = dict(HOME=str(home / 'me'), CODEX_HOME=str(home / 'codex'), CLAUDE_CONFIG_DIR=str(home / 'claude'), PATH=f'{home}/bin:/usr/bin:/bin', ANTHROPIC_BASE_URL=web, ANTHROPIC_API_KEY='made-up', BLOODCRAFT_HOME=str(home), BLOODCRAFT_SOCKET=str(home / 's'), BLOODCRAFT_ONLY_PATH='1')
    bcraft = str(ROOT / '.build/bcraft'); subprocess.run([bcraft, 'agent', 'add', me], env=env, capture_output=True); print(subprocess.run([home / 'bin' / me, '--version'], env=env, capture_output=True, text=True).stdout.strip())
    asked = lambda: [h for h in hits if '/messages' in h[1] or '/responses' in h[1]]; talk, times, quiet = '11111111-1111-4111-8111-111111111111', {'cold': [], 'ahead': []}, True
    for k in range(6):
        ahead, new = k % 2 == 1, k == 0; hits.clear(); (home / '.agents/ivo.told').unlink(missing_ok=True)
        job = dict(id='1', who='ivo', asker='', ask='', prompt='', mind='You are ivo.', place={}, session=talk, resume=not new, picture='', sock=str(home / 's'), home=str(home), agent='', pace='quick'); whole = json.dumps(job | dict(ask='hi', prompt=f'request {k}'))
        (home / 'job').write_text(json.dumps(job) if ahead else whole); t = time.time(); p = subprocess.Popen([bcraft, 'agent', 'ahead' if ahead else 'run', str(home / 'job')], env=env, stdout=subprocess.PIPE, text=True)
        if ahead:
            time.sleep(6); before = [h[1] for h in hits]; quiet = quiet and not asked(); (home / '.agents/x').write_text(whole); t = time.time(); (home / '.agents/x').rename(home / '.agents/ivo.told')
        ev = [json.loads(l) for l in p.communicate(timeout=60)[0].splitlines()]; talk = next((e['session'] for e in ev if e['event'] == 'ready' and e['session']), talk); q = asked()
        if not q or ev[-1]['event'] != 'done': print('  ', 'ahead' if ahead else 'cold', 'went wrong:', ev[-2:]); continue
        times['ahead' if ahead else 'cold'].append(q[0][0] - t); text = json.dumps(q[0][2])
        if ahead: print(f'   while it waited it sent {before or "nothing"}; asked once: {len(q) == 1}; remembers the talk: {"request 0" in text}; effort: {(q[0][2].get("output_config") or q[0][2].get("reasoning") or {}).get("effort")}')
    print('   seconds until its model is asked: ' + '; '.join(f'{n} ' + ' '.join(f'{x:.2f}' for x in v) for n, v in times.items()), '' if quiet else '\n   IT ASKED ITS MODEL WHILE IT WAITED'); shutil.rmtree(home, ignore_errors=True); return quiet


s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Model); threading.Thread(target=s.serve_forever, daemon=True).start(); web = f'http://127.0.0.1:{s.server_port}'
sys.exit(0 if all([audit(n) for n in (sys.argv[1:] or ('claude', 'codex')) if shutil.which(n)]) else 1)
