#!/usr/bin/env python3
"""The smallest useful agent server for Bloodcraft: one file, standard library only. Copy it and replace `think`.

    BLOODCRAFT_TOKEN=secret python3 agent_server.py [PORT] [ADDRESS]
    bcraft agent add box server http://ADDRESS:PORT/job

The game POSTs a job here and this program answers with one JSON event per line for as long as it works. When it
wants one of the game's tools it says so in the same stream, and the game POSTs the result back to this same
address. So the game needs to reach this machine, but this machine never has to reach the game. See docs/AGENTS.md."""
import hmac, json, os, queue, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = os.environ.get('BLOODCRAFT_TOKEN', '')
MOST = 32 << 20
waiting = {}   # (job, call id) -> where its result goes
jobs = {}      # job -> an Event that is set when the game gives up on it


class Job:
    """What `think` works with."""
    def __init__(self, job, send):
        self.__dict__.update(job); self.id, self._send, self._n = job['job'], send, 0
        self.stopped = jobs.setdefault(self.id, threading.Event())

    def thinking(self): self._send({'event': 'thinking'})
    def say(self, text): self._send({'event': 'says', 'text': text})

    def tool(self, name, **args):
        """Uses one of the game's tools: (whether it worked, its words)."""
        self._n += 1; key, box = (self.id, str(self._n)), queue.Queue(1); waiting[key] = box
        self._send({'event': 'tool', 'id': key[1], 'name': name, 'args': args})
        try:
            while not self.stopped.is_set():
                try: r = box.get(timeout=1)
                except queue.Empty: continue
                return r['ok'], '\n'.join(c['text'] for c in r['content'] if c['type'] == 'text')
            raise ConnectionError('the job was cancelled')
        finally: waiting.pop(key, None)


def think(job):
    """Replace this. `job.prompt` is the whole message, `job.ask` the player's own words, `job.mind` how to behave,
    `job.place` where they are, `job.tools` what `job.tool(...)` can do, `job.session` the talk this belongs to."""
    job.say('A lamp, coming up.')
    x, y, z = job.place.get('in_front', [0, 60, 0])
    ok, words = job.tool('run', commands=f'set {x} {y} {z} ribplank\nset {x} {y + 1} {z} emberlamp')
    job.say('There you are.' if ok else 'That did not work.')


class Door(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *_): pass
    def refuse(self, code, why):
        b = why.encode(); self.send_response(code); self.send_header('Content-Length', str(len(b))); self.send_header('Connection', 'close'); self.end_headers(); self.wfile.write(b); self.close_connection = True

    def do_POST(self):
        if TOKEN and not hmac.compare_digest(self.headers.get('Authorization', ''), 'Bearer ' + TOKEN): return self.refuse(401, 'wrong token')
        try: m = json.loads(self.rfile.read(min(int(self.headers.get('Content-Length', 0)), MOST)))
        except ValueError: return self.refuse(400, 'not JSON')
        kind = m.get('type')
        if kind == 'result':
            box = waiting.get((m.get('job'), m.get('id')))
            if box and box.empty(): box.put(m)
            return self.refuse(200, 'ok')
        if kind == 'cancel':
            if m.get('job') in jobs: jobs[m['job']].set()
            return self.refuse(200, 'ok')
        if kind != 'job': return self.refuse(400, 'type is job, result or cancel')
        self.send_response(200); self.send_header('Content-Type', 'application/x-ndjson'); self.send_header('Connection', 'close'); self.end_headers(); self.close_connection = True
        lock = threading.Lock()
        def send(e):
            with lock: self.wfile.write(json.dumps(e).encode() + b'\n'); self.wfile.flush()
        job = Job(m, send)
        try: send({'event': 'ready', 'session': m.get('session', '')}); think(job); send({'event': 'done'})
        except (BrokenPipeError, ConnectionError): pass
        except Exception as e:
            try: send({'event': 'failed', 'why': f'{type(e).__name__}: {e}'})
            except OSError: pass
        finally: jobs.pop(job.id, None)


if __name__ == '__main__':
    port, address = int(sys.argv[1]) if len(sys.argv) > 1 else 8787, sys.argv[2] if len(sys.argv) > 2 else '127.0.0.1'
    if address != '127.0.0.1' and not TOKEN: sys.exit('Set BLOODCRAFT_TOKEN before letting other machines in.')
    print(f'agent server on http://{address}:{port}/job'); ThreadingHTTPServer((address, port), Door).serve_forever()
