"""Just enough JSON Schema to hold our messages to the MCP specification. Unknown keywords are an error, so
nothing is silently skipped."""
import re
KNOWN = {'$ref', '$schema', '$comment', 'type', 'const', 'enum', 'required', 'properties', 'additionalProperties', 'items', 'anyOf', 'allOf',
         'minimum', 'maximum', 'format', 'title', 'description', 'default', '$defs'}
TYPES = {'object': lambda v: isinstance(v, dict), 'array': lambda v: isinstance(v, list), 'string': lambda v: isinstance(v, str), 'boolean': lambda v: isinstance(v, bool),
         'integer': lambda v: isinstance(v, int) and not isinstance(v, bool), 'number': lambda v: isinstance(v, (int, float)) and not isinstance(v, bool), 'null': lambda v: v is None}


def problems(v, s, root=None, at='$'):
    """Every way `v` breaks schema `s`."""
    root = root or s
    if s is True: return []
    odd = set(s) - KNOWN
    if odd: return [f'{at}: this checker does not know {odd}']
    if '$ref' in s: return problems(v, root['$defs'][s['$ref'].rsplit('/', 1)[1]], root, at)
    out = []
    kinds = s.get('type', [])
    kinds = [kinds] if isinstance(kinds, str) else kinds
    if kinds and not any(TYPES[k](v) for k in kinds): return [f'{at}: {str(v)[:60]!r} is not {kinds}']
    if 'const' in s and v != s['const']: out.append(f'{at}: {v!r} is not {s["const"]!r}')
    if 'enum' in s and v not in s['enum']: out.append(f'{at}: {v!r} is not one of {s["enum"]}')
    if TYPES['number'](v) and not s.get('minimum', v) <= v <= s.get('maximum', v): out.append(f'{at}: {v} is out of range')
    if s.get('format') == 'uri' and isinstance(v, str) and not re.match(r'^[a-z][a-z0-9+.-]*:\S+$', v): out.append(f'{at}: {v!r} is not a URI')
    if isinstance(v, dict):
        out += [f'{at}: no {k}' for k in s.get('required', []) if k not in v]
        for k, x in v.items():
            sub = s.get('properties', {}).get(k, s.get('additionalProperties', True))
            if sub is False: out.append(f'{at}: unexpected {k}')
            else: out += problems(x, sub, root, f'{at}.{k}')
    if isinstance(v, list) and 'items' in s:
        for i, x in enumerate(v): out += problems(x, s['items'], root, f'{at}[{i}]')
    for sub in s.get('allOf', []): out += problems(v, sub, root, at)
    if 'anyOf' in s:
        tries = [problems(v, sub, root, at) for sub in s['anyOf']]
        if all(tries): out.append(f'{at}: fits none of {len(tries)} choices, e.g. {min(tries, key=len)[0]}')
    return out


def lint(s, at='$'):
    """What is wrong with a tool's own schema."""
    odd = set(s) - KNOWN
    out = [f'{at}: unknown keyword {k}' for k in odd]
    if 'type' in s and s['type'] not in TYPES: out.append(f'{at}: no type {s["type"]}')
    if s.get('type') == 'object':
        for k in s.get('required', []):
            if k not in s.get('properties', {}): out.append(f'{at}: requires {k}, which has no schema')
        for k, x in s.get('properties', {}).items():
            out += lint(x, f'{at}.{k}')
            if not x.get('description'): out.append(f'{at}.{k}: no description')
    if 'enum' in s and (not s['enum'] or len(set(s['enum'])) != len(s['enum'])): out.append(f'{at}: empty or repeated enum')
    return out
