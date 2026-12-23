#!/usr/bin/env python3
"""Plays an MCP client, strictly, against `bcraft mcp` and a hidden game of its own.

Every reply is held to the specification's published schema, for the 2026-07-28 revision (no handshake, version in
every request) and for the 2025-11-25 one (initialize). A tool without a line in CALLS fails, so new ones get tested."""
import base64, json, os, re, select, shutil, socket, struct, subprocess, sys, tempfile, threading, time, zlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'mcp'))
from check import lint, problems

ROOT = Path(__file__).resolve().parent.parent
BCRAFT = str(ROOT / '.build/bcraft')
NEW, OLD = '2026-07-28', '2025-11-25'
SPEC = {v: json.loads((ROOT / f'tools/mcp/schema-{v}.json').read_text()) for v in (NEW, OLD)}
RESULT = {'initialize': 'InitializeResult', 'server/discover': 'DiscoverResult', 'tools/list': 'ListToolsResult', 'tools/call': 'CallToolResult', 'resources/list': 'ListResourcesResult',
          'resources/templates/list': 'ListResourceTemplatesResult', 'resources/read': 'ReadResourceResult', 'prompts/list': 'ListPromptsResult', 'prompts/get': 'GetPromptResult'}
bad, good = [], 0
lock = threading.Lock()


def expect(what, ok, more=''):
    global good
    with lock:
        if ok: good += 1
        else: bad.append(what); print(f'FAIL {what} {str(more)[:400]}')
    return ok


class Client:
    """One client process. `era` picks how it introduces itself."""
    def __init__(self, era, *args, env=None):
        self.era, self.n = era, 0
        self.p = subprocess.Popen([BCRAFT, 'mcp', *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        self.rest = b''

    def raw(self, data): self.p.stdin.write(data); self.p.stdin.flush()

    def line(self, wait=60.0):
        """The next message, or None if nothing comes."""
        end = time.time() + wait
        while b'\n' not in self.rest:
            if not select.select([self.p.stdout], [], [], max(0, end - time.time()))[0]: return None
            got = os.read(self.p.stdout.fileno(), 1 << 20)
            if not got: return None
            self.rest += got
        one, self.rest = self.rest.split(b'\n', 1)
        return json.loads(one)

    def meta(self): return {'io.modelcontextprotocol/protocolVersion': NEW, 'io.modelcontextprotocol/clientInfo': {'name': 'mcp_test', 'version': '1'}, 'io.modelcontextprotocol/clientCapabilities': {}}

    def ask(self, method, params=None, id=None):
        """Sends a request and returns the whole reply, already checked against the specification."""
        self.n += 1
        id = self.n if id is None else id
        params = dict(params or {})
        if self.era == NEW: params['_meta'] = self.meta()
        self.raw((json.dumps({'jsonrpc': '2.0', 'id': id, 'method': method, 'params': params}) + '\n').encode())
        r = self.line()
        if not expect(f'{method} is answered', r is not None): return {'error': {'code': 0, 'message': 'silence'}}
        expect(f'{method} echoes its id', r.get('id') == id, r)
        kind = 'JSONRPCErrorResponse' if 'error' in r else 'JSONRPCResultResponse'
        wrong = problems(r, SPEC[self.era]['$defs'][kind], SPEC[self.era])
        if 'result' in r and method in RESULT: wrong += problems(r['result'], SPEC[self.era]['$defs'][RESULT[method]], SPEC[self.era])
        expect(f'{method} fits the {self.era} schema', not wrong, wrong)
        if 'result' in r and self.era == NEW: expect(f'{method} names the server', r['result']['_meta']['io.modelcontextprotocol/serverInfo']['name'] == 'bloodcraft', r)
        return r

    def call(self, tool, args=None):
        r = self.ask('tools/call', {'name': tool, 'arguments': args or {}})
        return r.get('result') or {'content': [{'type': 'text', 'text': str(r)}], 'isError': True}

    def hello(self):
        r = self.ask('initialize', {'protocolVersion': OLD, 'capabilities': {}, 'clientInfo': {'name': 'mcp_test', 'version': '1'}})
        self.raw(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        return r

    def close(self):
        self.p.stdin.close()
        try: code = self.p.wait(5)
        except subprocess.TimeoutExpired: self.p.kill(); code = 'never'
        expect('leaves when its input closes', code == 0, code)
        expect('says nothing after the last answer', not self.rest and not self.p.stdout.read(), self.rest)


def words(r): return '\n'.join(c.get('text', '') for c in r['content'])


PLUGIN = 'namespace mcptest\npub fn on_event(e: sdk.Event) needs { sdk.Game } { if e.is("load") { sdk.run("defblock mcptest_block") } }\n'
def dot(): return base64.b64encode(b'\x89PNG\r\n\x1a\n' + b''.join(struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d)) for k, d in ((b'IHDR', struct.pack('>IIBBBBB', 2, 2, 8, 2, 0, 0, 0)), (b'IDAT', zlib.compress(b'\0\xff\xff\xff\0\0\0' * 2)), (b'IEND', b'')))).decode()


# tool -> [(arguments, what the answer must contain)], in order.
CALLS = {
    'run': [({'commands': 'set 3 100 3 bonebrick\nget 3 100 3'}, 'bonebrick'), ({'commands': '# nothing'}, 'error')],
    'look_around': [({}, 'bonestone')],
    'screenshot': [({}, None)],
    'plugin_guide': [({}, 'on_event')],
    'write_plugin': [({'name': 'mcptest', 'source': PLUGIN}, 'running'), ({'name': 'mcptest', 'source': PLUGIN.replace('e.is(', 'e.isnt('), 'from': 1}, 'did not build'), ({'name': 'mcptest', 'source': PLUGIN + '// more\n'}, 'read_plugin'), ({'name': 'mcptest', 'source': PLUGIN + '// more\n', 'from': 1}, 'version 2'), ({'name': 'mcpduo', 'source': PLUGIN.replace('mcptest', 'mcpduo'), 'file': 'main.blood'}, 'version 1'), ({'name': 'mcpduo', 'source': 'Mod { name: "Duo", version: "1.0.0" }', 'file': 'mod.blood', 'from': 1}, 'version 2'), ({'name': '../evil', 'source': PLUGIN}, 'lowercase')],
    'read_plugin': [({'name': 'mcptest'}, 'namespace mcptest'), ({'name': 'mcptest'}, 'from=2'), ({'name': 'mcpduo'}, '==== mod.blood'), ({'name': 'nothere'}, 'no plugin')],
    'list_plugins': [({}, 'mcptest'), ({}, 'on this computer')],
    'place_layout': [({'x': 40, 'y': 100, 'z': 40, 'layers': '###\n#.#\n###\n*2\n\n ', 'key': '# bonebrick'}, '27 blocks'), ({'x': 0, 'y': 100, 'z': 0, 'layers': '#q', 'key': '# bonebrick'}, "doesn't say what"), ({'x': 0, 'y': 100, 'z': 0, 'layers': '#', 'key': '# nonsense_block'}, 'error')],
    'read_region': [({'x1': 40, 'y1': 100, 'z1': 40, 'x2': 42, 'y2': 102, 'z2': 42}, 'bonebrick'), ({'x1': 0, 'y1': 0, 'z1': 0, 'x2': 200, 'y2': 9, 'z2': 9}, 'at most')],
    'find_flat': [({'wide': 7, 'deep': 5}, 'ok')],
    'blueprint': [({'action': 'list'}, 'nothing saved'), ({'action': 'save', 'name': 'ring', 'x': 40, 'y': 100, 'z': 40, 'x2': 42, 'y2': 102, 'z2': 42}, 'saved'), ({'action': 'place', 'name': 'ring', 'x': 50, 'y': 100, 'z': 40, 'turn': 1}, '27 blocks'), ({'action': 'place', 'name': '../x'}, 'lowercase')],
    'deliver': [({'what': 'bonebrick', 'count': 3}, 'ok'), ({'what': 'bonebrick', 'where': 'at 44 100 44'}, 'stands at'), ({'what': 'no_such_thing'}, 'error')],
    'change_box': [({'action': 'move', 'x1': 0, 'y1': 100, 'z1': 0, 'x2': 1, 'y2': 100, 'z2': 1, 'x': 3}, '--as NAME')],
    'undo': [({}, 'nothing of yours')], 'cancel': [({}, '--as NAME')], 'remember': [({'words': 'x'}, '--as NAME')], 'wait_built': [({}, '--as NAME')], 'crew': [({}, 'nobody')],
    'remove_plugin': [({'name': 'mcptest'}, 'is gone'), ({'name': 'mcptest'}, 'no plugin'), ({'name': 'mcpduo'}, 'is gone')],
    'query': [({'what': w}, '{') for w in ('player', 'players', 'world', 'creatures', 'machines', 'blocks', 'items', 'kinds', 'recipes', 'machine_kinds', 'commands')] + [({'what': 'creatures', 'reach': 12.5}, 'creatures'), ({'what': 'region', 'box': '0 60 0 3 61 3'}, 'palette'), ({'what': 'region'}, 'error'), ({'what': 'player', 'name': 'x\nsay smuggled'}, 'error')],
    'build': [({'shape': 'tower', 'at': '200 70 200', 'options': 'r=4 h=12'}, 'ok'), ({'shape': 'bridge', 'at': '200 90 230', 'to': '220 90 230'}, 'ok'), ({'shape': 'house', 'at': 'nowhere'}, 'error')],
    'write_text': [({'at': '200 100 250', 'words': 'HI\nYOU', 'block': 'bonebrick', 'facing': 'south'}, 'ok')],
    'script': [({'source': 'for i = 1 to n\nset {300 + i} 100 0 bonebrick\nend\nprint did {n}', 'values': 'n=4'}, 'did 4'), ({'source': 'set {x} 1 1 bonebrick', 'values': 'x=7', 'dry': True}, 'set 7 1 1 bonebrick'), ({'source': '\nrepeat 3'}, 'line 2'), ({'source': 'pos', 'values': 'x'}, 'NAME=NUMBER')],
    'export_schematic': [({'file': 'hello', 'box': '200 100 250 210 107 250'}, 'Saved hello.schem'), ({'file': 'hello', 'box': '0 0 0 1 1 1'}, 'already exists'), ({'file': '../hello', 'box': '0 0 0 1 1 1'}, 'plain name'), ({'file': 'b', 'box': '0 0 0'}, 'box:')],
    'import_schematic': [({'file': 'hello.schem', 'at': '200 110 250', 'turn': 90}, 'schematic'), ({'file': 'missing', 'at': '0 90 0'}, 'It holds: hello.schem'), ({'file': '/etc/passwd', 'at': '0 90 0'}, 'plain name')],
    'wear_skin': [({'text': (ROOT / 'skins/mossback.skin').read_text()}, None), ({'text': 'skin x\nfill nowhere red'}, 'line 2'), ({'text': 'hello'}, 'Nothing changed'), ({'text': (ROOT / 'skins/palemoth.skin').read_text(), 'companion': 'ivo'}, None), ({'text': 'skin x', 'companion': '../ivo'}, 'lowercase')],
    'read_skin': [({}, 'skin mossback'), ({}, '# Skins as text'), ({'companion': 'ivo'}, 'skin palemoth')],
    'draw_picture': [({'at': '230 100 250', 'data': dot(), 'facing': 'south', 'width': 2}, '4 blocks'), ({'at': '230 100 250', 'data': '!!'}, 'base64'), ({'at': '230 100 250'}, 'data or file'), ({'at': '230 100 250', 'file': 'hello.schem'}, "can't read")],
}


def tools(c):
    listed = c.ask('tools/list')['result']['tools']
    expect('tools come in the same order every time', listed == c.ask('tools/list')['result']['tools'])
    names = [t['name'] for t in listed]
    expect('tool names are unique', len(set(names)) == len(names), names)
    for t in listed:
        expect(f'{t["name"]} has a legal name', re.fullmatch(r'[A-Za-z0-9_.-]{1,128}', t['name']))
        expect(f'{t["name"]} has a sound schema', not lint(t['inputSchema']), lint(t['inputSchema']))
        expect(f'{t["name"]} is closed to stray arguments', t['inputSchema'].get('additionalProperties') is False)
        expect(f'{t["name"]} says what it does', len(t.get('description', '')) > 20)
        expect(f'{t["name"]} has a line in CALLS', t['name'] in CALLS)
    return {t['name']: t for t in listed}


def every_tool(listed):
    c = Client(NEW)
    for name, tries in CALLS.items():
        if not expect(f'{name} is listed', name in listed): continue
        for args, want in tries:
            args = args() if callable(args) else args
            expect(f'{name}: the test itself follows the schema', not problems(args, listed[name]['inputSchema']), args)
            r = c.call(name, args)
            if want is None:
                raw = base64.b64decode(r['content'][0].get('data', ''))
                expect(f'{name} gives a picture', raw[:8] == b'\x89PNG\r\n\x1a\n', words(r))
            else: expect(f'{name} {str(args)[:60]} answers with {want}', want in words(r), words(r))
            if 'outputSchema' in listed[name] and not r['isError']: expect(f'{name} gives its structured answer', isinstance(r.get('structuredContent'), dict) and not problems(r['structuredContent'], listed[name]['outputSchema']), r)
    c.close()


def pages(era):
    """Resources and prompts, in one era."""
    c = Client(era)
    if era == OLD: c.hello()
    listed = c.ask('resources/list')['result']['resources']
    expect('addresses are unique', len({r['uri'] for r in listed}) == len(listed) > 5)
    for r in listed:
        got = c.ask('resources/read', {'uri': r['uri']})
        if not expect(f'{r["uri"]} can be read', 'result' in got, got): continue
        t = got['result']['contents'][0]
        expect(f'{r["uri"]} is what it says', t['mimeType'] == r['mimeType'] and t['uri'] == r['uri'] and len(t['text']) > 20 and (r['mimeType'] != 'application/json' or isinstance(json.loads(t['text']), dict)), t['text'][:200])
    expect('there is a template for plugins', c.ask('resources/templates/list')['result']['resourceTemplates'][0]['uriTemplate'] == 'bloodcraft://plugin/{name}')
    for u in ('bloodcraft://nope', 'bloodcraft://plugin/../../etc/passwd', 'file:///etc/passwd', 'bloodcraft://plugin/nothere'):
        r = c.ask('resources/read', {'uri': u}); expect(f'{u} is not found', r.get('error', {}).get('code') == (-32602 if era == NEW else -32002) and r['error']['data']['uri'] == u, r)
    for p in c.ask('prompts/list')['result']['prompts']:
        r = c.ask('prompts/get', {'name': p['name'], 'arguments': {a['name']: 'a "red" barn' for a in p['arguments']}})
        said = r['result']['messages'][0]['content']['text']
        expect(f'prompt {p["name"]} uses its arguments', 'a "red" barn' in said and '{' not in said, said)
        for t in re.findall(r'\b(?:look_around|query|build|script|run|screenshot|\w+_plugins?|plugin_guide)\b', said): expect(f'prompt {p["name"]} names real tools: {t}', t in CALLS, t)
        expect(f'prompt {p["name"]} wants what it requires', c.ask('prompts/get', {'name': p['name']})['error']['code'] == -32602)
    expect('an unknown prompt', c.ask('prompts/get', {'name': 'nope'})['error']['code'] == -32602)
    expect('a prompt needs a name', c.ask('prompts/get')['error']['code'] == -32602)
    expect('a read needs an address', c.ask('resources/read')['error']['code'] == -32602)
    for m in ('resources/list', 'prompts/list'): expect(f'{m} refuses a made-up cursor', c.ask(m, {'cursor': 'x'})['error']['code'] == -32602)
    c.close()


def pages_new(_): pages(NEW)
def pages_old(_): pages(OLD)


def bad_input(listed):
    c = Client(NEW)
    def code(what, data, want, id=...):
        c.raw(data if isinstance(data, bytes) else (json.dumps(data) + '\n').encode())
        r = c.line() or {}
        expect(f'{what} is refused with {want}', r.get('error', {}).get('code') == want, r)
        if id is not ...: expect(f'{what} keeps its id', r.get('id') == id, r)
    def req(id, method, params): return {'jsonrpc': '2.0', 'id': id, 'method': method, 'params': params}
    code('broken JSON', b'{"jsonrpc":\n', -32700)
    code('two values on a line', b'{} {}\n', -32700)
    code('invalid UTF-8', b'{"jsonrpc":"2.0","id":1,"method":"\xff\xfe"}\n', -32602)
    code('a batch', [req(1, 'tools/list', {'_meta': c.meta()})], -32600)
    code('a bare string', '"hi"', -32600)
    code('a null id', req(None, 'tools/list', {'_meta': c.meta()}), -32600)
    code('a fractional id', req(1.5, 'tools/list', {'_meta': c.meta()}), -32600)
    code('no jsonrpc', {'id': 7, 'method': 'tools/list'}, -32600, 7)
    code('a wrong jsonrpc', {'jsonrpc': '1.0', 'id': 7, 'method': 'tools/list'}, -32600, 7)
    code('no method', {'jsonrpc': '2.0', 'id': 'q'}, -32600, 'q')
    code('params in a list', req(8, 'tools/list', []), -32602, 8)
    code('neither era', req(9, 'tools/list', {}), -32602, 9)
    code('no capabilities', req(10, 'tools/list', {'_meta': {'io.modelcontextprotocol/protocolVersion': NEW}}), -32602, 10)
    r_ = dict(c.meta()); r_['io.modelcontextprotocol/protocolVersion'] = '1900-01-01'
    c.raw((json.dumps(req(11, 'server/discover', {'_meta': r_})) + '\n').encode()); r = c.line() or {}
    expect('an unknown version is refused properly', not problems(r, SPEC[NEW]['$defs']['UnsupportedProtocolVersionError'], SPEC[NEW]) and NEW in r['error']['data']['supported'], r)
    for m in ('nope', 'ping', 'initialize', 'subscriptions/listen', 'logging/setLevel'): expect(f'{m} is unknown to {NEW}', c.ask(m)['error']['code'] == -32601)
    expect('an unknown tool is a protocol error', c.ask('tools/call', {'name': 'nope'})['error']['code'] == -32602)
    expect('a call needs a name', c.ask('tools/call', {})['error']['code'] == -32602)
    expect('arguments must be an object', c.ask('tools/call', {'name': 'run', 'arguments': 'x'})['error']['code'] == -32602)
    expect('a made-up cursor is refused', c.ask('tools/list', {'cursor': 'x'})['error']['code'] == -32602)
    for t in listed.values():
        props, need = t['inputSchema'].get('properties', {}), t['inputSchema'].get('required', [])
        r = c.call(t['name'], {'zz': 1}); expect(f'{t["name"]} refuses a stray argument', r['isError'] and 'zz' in words(r), words(r))
        if need: r = c.call(t['name']); expect(f'{t["name"]} names what is missing', r['isError'] and need[0] in words(r), words(r))
        for k in list(props)[:1]: r = c.call(t['name'], {k: ['x']}); expect(f'{t["name"]} refuses a wrong type', r['isError'] and k in words(r), words(r))
    # Notifications, known or not, and answers nobody asked for get silence.
    for m in ('notifications/cancelled', 'notifications/initialized', 'made/up', 'tools/list'): c.raw((json.dumps({'jsonrpc': '2.0', 'method': m}) + '\n').encode())
    c.raw(b'{"jsonrpc":"2.0","id":5,"result":{}}\n\n   \n')
    expect('notifications get no reply', c.line(0.2) is None)
    expect('an id may be text', c.ask('tools/list', id='a "quoted" \u2603 id').get('result'))
    c.close()


def big(_):
    c = Client(NEW)
    many = '\n'.join(f'set {i % 40} 110 {i // 40 % 40} bonebrick' for i in range(60000))
    r = c.call('run', {'commands': many})
    expect('60000 commands in one call all run', words(r).count('ok 1') == 60000, words(r)[:200])
    r = c.call('run', {'commands': 'say ' + 'x' * 3000000 + '\npos'})
    expect('one endless command is refused and the game lives', 'error' in words(r) and 'ok x=' in words(r), words(r)[-200:])
    c.raw(b'{"jsonrpc":"2.0","id":1,"method":"' + b'x' * 9000000 + b'"}\n')
    expect('a message past the limit is refused', (c.line() or {}).get('error', {}).get('code') == -32600)
    expect('and the next one works', c.ask('tools/list').get('result'))
    c.close()


def legacy(_):
    c = Client(OLD)
    r = c.ask('initialize', {'protocolVersion': '1999-01-01', 'capabilities': {}, 'clientInfo': {'name': 't', 'version': '1'}})
    expect('an unknown version is answered with ours', r['result']['protocolVersion'] == OLD, r)
    c.close()
    c = Client(OLD)
    r = c.hello()
    expect('initialize agrees on the version', r['result']['protocolVersion'] == OLD, r)
    expect('ping', c.ask('ping')['result'] == {})
    tools(c)
    expect('an older client can run commands', 'ok x=' in words(c.call('run', {'commands': 'pos'})))
    c.close()


def together(_):
    """Two clients of different eras at once; nobody gets the other's answers."""
    def one(k, era):
        c = Client(era)
        if era == OLD: c.hello()
        for i in range(40):
            r = words(c.call('run', {'commands': f'set {k} {60 + i} 0 {"bonebrick" if (i + k) % 2 else "blackglass"}\nget {k} {60 + i} 0'}))
            expect(f'client {k} hears its own answer', r.endswith('bonebrick' if (i + k) % 2 else 'obsidian'), r)
        c.close()
    ts = [threading.Thread(target=one, args=a) for a in ((50, NEW), (51, OLD))]
    [t.start() for t in ts]; [t.join() for t in ts]


def start(home, *args):
    """A game with a home and a socket of its own."""
    for d in ('plugins', 'worlds'): (home / d).mkdir(parents=True)
    for d in ('sdk', 'docs'): (home / d).symlink_to(ROOT / d)
    env = dict(os.environ, BLOODCRAFT_HOME=str(home), BLOODCRAFT_SOCKET=str(home / 's'))
    log = open(home / 'log', 'w')
    return subprocess.Popen([str(ROOT / '.build/bloodcraft'), *args], stdout=log, stderr=log, env=env), env


def until(env, line, want, secs=60):
    end = time.time() + secs
    while time.time() < end:
        if want in subprocess.run([BCRAFT, *line.split()], capture_output=True, text=True, env=env).stdout: return True
        time.sleep(0.05)
    return False


def afar(_):
    """A player in somebody else's world: `bcraft mcp` talks to their game, and their game to the server."""
    base = Path(os.environ['BLOODCRAFT_HOME']) / 'afar'
    with socket.socket() as s: s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]
    server, there = start(base / 'srv', '--server', '--fresh', '--creative', '--port', str(port), '--world', 'faraway')
    here = guest = None
    try:
        if not expect('the server starts', until(there, 'who', 'ok'), (base / 'srv/log').read_text()): return
        # Bea comes in by the menu, as most people do, with a hand on the mouse instead of an option.
        (base / 'bea.play').write_text('\n'.join(['until 60 see Settings', 'on Servers', 'click left', 'wait 0.3', 'on Add a server', 'click left', 'wait 0.3', 'on 192.168.1.20', 'click left', 'hold ctrl', 'tap a', 'free ctrl',
                                                 'wait 0.1', f'type 127.0.0.1:{port}', 'wait 0.1', 'on Save and join', 'click left', 'wait 160']) + '\n')
        guest, bea = start(base / 'bea', '--menu', '--name', 'bea', '--script', str(base / 'bea.play'), '--hidden', '170', '--size', '1280,720')
        here, mine = start(base / 'ada', '--join', f'127.0.0.1:{port}', '--name', 'ada', '--hidden', '170', '--size', '320,200')
        if not expect('ada gets in', until(there, 'who', 'ada'), (base / 'ada/log').read_text()): return
        # Under load the window opens well after the server has let her in.
        if not expect('her game answers', until(mine, 'pos', 'ok x='), (base / 'ada/log').read_text()): return
        expect('tools reach a game that joined from the menu, and know where it is', until(bea, 'place', f'"server":"127.0.0.1:{port}"'), (base / 'bea/log').read_text())
        c = Client(NEW, env=mine)
        def says(what, want, bad, tool, **args): r = c.call(tool, args); return expect(what, want in words(r) and r['isError'] == bad, words(r))
        says('a guest is told who may write plugins', 'admin', True, 'write_plugin', name='faraway', source=PLUGIN.replace('mcptest', 'faraway'))
        says('and who may build', 'operator', True, 'run', commands='set 3 100 3 bonebrick')
        says('but may look', 'ok x=', False, 'run', commands='pos')
        subprocess.run([BCRAFT, 'role', 'ada', 'admin'], env=there, capture_output=True)
        says('an admin adds a plugin, and hears where', f'faraway on 127.0.0.1:{port}, as its admin', False, 'write_plugin', name='faraway', source=PLUGIN.replace('mcptest', 'faraway'))
        expect('it went to the server and nowhere else', (base / 'srv/plugins/faraway.blood').exists() and not list((base / 'ada/plugins').iterdir()))
        says('its source comes back', 'namespace faraway', False, 'read_plugin', name='faraway')
        says('compiler errors come back too', 'did not build', True, 'write_plugin', name='faraway', source='namespace faraway\npub fn on_event(e: sdk.Event) needs { sdk.Game } { nonsense() }\n', **{'from': 1})
        says('the list says whose it is', f'127.0.0.1:{port}', False, 'list_plugins')
        r = c.call('query', {'what': 'blocks'}); expect('a long answer arrives whole', len(r.get('structuredContent', {}).get('blocks', [])) > 50, words(r)[-200:])
        r = c.call('run', {'commands': '\n'.join(f'set {i} 100 5 bonebrick' for i in range(300))}); expect('300 commands all arrive', words(r).count('ok 1') == 300, words(r)[-300:])
        expect('and happened there', until(there, 'get 299 100 5', 'bonebrick'))
        r = c.call('screenshot'); expect('a picture is taken here', r['content'][0]['type'] == 'image' and list((base / 'ada').glob('shots/*.png')) and not list((base / 'srv').glob('shots/*.png')), words(r))
        subprocess.run([BCRAFT, 'role', 'ada', 'guest'], env=there, capture_output=True)
        says('a role taken away is gone at once', 'admin', True, 'remove_plugin', name='faraway')
        subprocess.run([BCRAFT, 'role', 'ada', 'admin'], env=there, capture_output=True)
        says('and removed by an admin', 'is gone', False, 'remove_plugin', name='faraway')
        # Asking all the while, since the line may break under a question or between two.
        server.send_signal(2); slow = 0; more = 5
        while more:
            t = time.time()
            r = c.call('run', {'commands': 'pos'}); slow = max(slow, time.time() - t)
            if server.poll() is not None: more -= 1
        expect('a server that has gone is an error, not silence', r['isError'] and slow < 15, (slow, r))
        c.close()
    finally:
        for p in (here, guest, server):
            if p and p.poll() is None:
                p.send_signal(2)
                try: p.wait(60)
                except subprocess.TimeoutExpired: p.kill(); expect('the games stop', False)


def alone():
    """With no game running, every answer is still an answer."""
    env = dict(os.environ, BLOODCRAFT_SOCKET='/nonexistent/x.sock')
    r = subprocess.run([BCRAFT, 'mcp'], input=json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': 'run', 'arguments': {'commands': 'pos'}, '_meta': Client.meta(None)}}).encode(), stdout=subprocess.PIPE, env=env)
    r = json.loads(r.stdout)
    expect('no game: the tool says so', r['result']['isError'] and 'bcraft play' in words(r['result']), r)


def main():
    t0 = time.time()
    os.makedirs(ROOT / '.build', exist_ok=True)
    home = Path(tempfile.mkdtemp(prefix='mcp.', dir=ROOT / '.build'))
    for d in ('plugins', 'worlds'): (home / d).mkdir()
    for d in ('sdk', 'docs'): (home / d).symlink_to(ROOT / d)
    os.environ.update(BLOODCRAFT_HOME=str(home), BLOODCRAFT_SOCKET=str(home / 'g.sock'))
    log = open(home / 'log', 'w')
    game = subprocess.Popen([str(ROOT / '.build/bloodcraft'), '--solo', '--fresh', '--creative', '--hidden', '170', '--size', '320,200'], stdout=log, stderr=log)
    try:
        for _ in range(2000):
            if subprocess.run([BCRAFT, 'pos'], capture_output=True).returncode == 0: break
            time.sleep(0.02)
        c = Client(NEW)
        found = c.ask('server/discover')['result']
        expect('discover lists the version', found['supportedVersions'] == [NEW], found)
        listed = tools(c)
        c.close()
        def guard(f):
            def run(*a):
                try: f(*a)
                except Exception as e: expect(f'{f.__name__} finishes', False, repr(e))
            return run
        jobs = [threading.Thread(target=guard(f), args=(listed,)) for f in (every_tool, bad_input, legacy, together, pages_new, pages_old, afar)]
        [j.start() for j in jobs]; [j.join() for j in jobs]
        guard(big)(listed)
        alone()
        expect('the game is still running', game.poll() is None)
    finally:
        game.send_signal(2)
        try: expect('the game exits cleanly', game.wait(10) == 0, open(home / 'log').read()[-400:])
        except subprocess.TimeoutExpired: game.kill(); expect('the game exits', False)
    if not bad: shutil.rmtree(home, ignore_errors=True)
    print(f'{"ok  " if not bad else "FAIL"} mcp: {good} checks passed, {len(bad)} failed, {time.time() - t0:.1f} s')
    return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
