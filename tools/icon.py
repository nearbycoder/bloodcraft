#!/usr/bin/env python3
"""icon.py   draws the game's icon and writes every file made from it: for the game, its packages and the website

The icon is the B of our name (tools/type/wordmark.txt) cut from bone, with an ember in its lower opening, on a
wall of dark blocks. There are two drawings of it. `large` is for 48 pixels and up. `small` is for 16 and 32: it lies
on a grid of 16 by 16, so that every edge falls between two pixels. Change them here, never in the files.

It needs rsvg-convert and ImageMagick, only for whoever changes the icon: what it writes is committed."""
import base64, json, random, struct, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BODY = "M0 4 43 4 57 15 57 38 48 50 61 61 61 86 45 100 0 100 7 92 7 12Z"
UPPER = "M23 19V43H33L39 37V24L37 19Z"
LOWER = "M23 57V85H36L43 80V63L37 57Z"
EMBER = "M33 58.5C33 58.5 40.5 67.5 40.5 74.5A7.5 7.5 0 0 1 25.5 74.5C25.5 67.5 33 58.5 33 58.5Z"


def fade(name, *stops, kind="linear"):
    way = 'x1="0" y1="0" x2="0" y2="1"' if kind == "linear" else 'cx=".5" cy=".5" r=".5"'
    inner = "".join(f'<stop offset="{at}" stop-color="{c}"{f" stop-opacity={chr(34)}{a[0]}{chr(34)}" if a else ""}/>' for at, c, *a in stops)
    return f'<{kind}Gradient id="{name}" {way}>{inner}</{kind}Gradient>'


def large(edge="tile", size=1.0):
    """edge: `tile` has round corners and a rim, `full` fills the square for whoever cuts a shape of their own.
    size: how large the letter is, 1 being right for a tile."""
    rx = 112 if edge == "tile" else 0
    defs = (fade("wall", (0, "#43172a"), (1, "#1a0810"))
            + fade("glow", (0, "#ff8a34", .8), (.45, "#c8361c", .34), (1, "#c8361c", 0), kind="radial")
            + fade("bone", (0, "#fffaf0"), (.5, "#f3e2cb"), (1, "#d2b397"))
            + fade("ember", (0, "#fff0b8"), (.45, "#ffa040"), (1, "#ea4a1c"))
            + f'<clipPath id="tile"><rect width="512" height="512" rx="{rx}"/></clipPath>')
    out = ['<rect width="512" height="512" fill="url(#wall)"/>']
    dice = random.Random(5)
    for y in range(4):
        for x in range(5):
            tint = "#ffb9a0" if dice.random() < .5 else "#000"
            out.append(f'<rect x="{x * 128 - (64 if y % 2 else 0) + 3}" y="{y * 128 + 3}" width="122" height="122" fill="{tint}" opacity="{dice.choice([.025, .05, .08])}"/>')
    b = ['<ellipse cx="250" cy="345" rx="270" ry="235" fill="url(#glow)"/>']
    s = 4.3

    def put(path, how, dx=0.0, dy=0):
        b.append(f'<path transform="translate({122 + dx:g} {34 + dy:g}) scale({s})" d="{path}" {how}/>')

    for i in range(26, 0, -2):  # its thickness
        put(BODY + UPPER + LOWER, f'fill-rule="evenodd" fill="{"#5a2c26" if i > 20 else "#8a5a47" if i > 8 else "#a9775e"}"', i * .5, i)
    put(LOWER, 'fill="#2a0a10"')
    put(LOWER, 'fill="url(#glow)"')
    put(BODY + UPPER + LOWER, 'fill-rule="evenodd" fill="url(#bone)"')
    put("M0 4H43L57 15V38M48 50 61 61V86", 'fill="none" stroke="#fff" stroke-width="1.5"')
    put(LOWER, 'fill="none" stroke="#ff9a4a" stroke-width="1.8"')
    put(EMBER, 'fill="url(#ember)"')
    at = 256 * (1 - size)
    out.append(f'<g transform="translate({at:g} {at:g}) scale({size})">{"".join(b)}</g>' if size != 1 else "".join(b))
    rim = '<rect x="5" y="5" width="502" height="502" rx="107" fill="none" stroke="#ffb27c" stroke-opacity=".4" stroke-width="8"/>' if edge == "tile" else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><defs>{defs}</defs><g clip-path="url(#tile)">{"".join(out)}</g>{rim}</svg>\n'


def small(style=""):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16">' + style
            + '<rect class="wall" width="16" height="16" rx="3" fill="#33101d"/>'
            '<path fill="#fff0da" fill-rule="evenodd" d="M3 2H11V3H12V4H13V6H12V7H11V8H12V9H13V12H12V13H11V14H3V13H4V3H3ZM7 4V7H10V4ZM7 9V12H10V9Z"/>'
            '<path fill="#ff7a2c" d="M7 9H10V12H7Z"/><path fill="#ffe29a" d="M8 9H9V10H8Z"/></svg>\n')


def run(*a, give=None):
    return subprocess.run(a, input=give, capture_output=True, check=True).stdout


def png(svg, px):
    """No dates and no names in it: only the picture."""
    shot = run("rsvg-convert", "-w", str(px), "-h", str(px), give=svg.encode())
    return run("magick", "png:-", "-strip", "-define", "png:compression-level=9", "-define", "png:exclude-chunks=all", "PNG32:-", give=shot)


def at(px):
    return png(small() if px <= 32 else large(), px)


def ico(sizes):
    pics = [at(n) for n in sizes]
    head, pos = struct.pack("<HHH", 0, 1, len(pics)), 6 + 16 * len(pics)
    for n, p in zip(sizes, pics):
        head += struct.pack("<BBBBHHII", n, n, 0, 0, 1, 32, len(p), pos)
        pos += len(p)
    return head + b"".join(pics)


def icns():
    # Apple's own tiles fill 824 of 1024 and the rest stays clear, or the icon looks too big beside others.
    inset = lambda svg: f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024"><image x="100" y="100" width="824" height="824" href="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}"/></svg>'
    body = b""
    for kind, px in ((b"ic11", 32), (b"ic12", 64), (b"ic07", 128), (b"ic13", 256), (b"ic08", 256), (b"ic14", 512), (b"ic09", 512), (b"ic10", 1024)):
        p = png(small(), px) if px <= 32 else png(inset(large()), px)
        body += kind + struct.pack(">I", len(p) + 8) + p
    return b"icns" + struct.pack(">I", len(body) + 8) + body


def window():
    """The window's icon as C, one character for each pixel, so that the game needs no file and no decoder for it."""
    signs = "".join(chr(c) for c in range(35, 127) if chr(c) not in "\\?")
    out = ["// Written by tools/icon.py. Change the drawing there, not here.", "#include <SDL3/SDL.h>", "#include <stdlib.h>", "#include <string.h>", ""]
    for px in (16, 32, 64, 128):
        few = run("magick", "png:-", "-colors", str(len(signs) - 4), "-depth", "8", "rgba:-", give=at(px))
        dots = [few[i:i + 4] for i in range(0, len(few), 4)]
        dots = [d if d[3] else b"\0\0\0\0" for d in dots]
        ink = sorted(set(dots))
        assert len(ink) <= len(signs), f"{len(ink)} colours"
        out.append(f"static const uint32_t ink{px}[] = {{{', '.join('0x' + d.hex() for d in ink)}}};")
        out.append(f"static const char dots{px}[] =")
        for y in range(px):
            out.append('  "' + "".join(signs[ink.index(d)] for d in dots[y * px:y * px + px]) + '"' + (";" if y == px - 1 else ""))
        out.append("")
    out.append(f'static const char signs[] = "{signs}";')
    out.append('''
static SDL_Surface *draw(const char *dots, const uint32_t *ink, int px) {
  SDL_Surface *s = SDL_CreateSurface(px, px, SDL_PIXELFORMAT_RGBA32); if (!s) return NULL;
  for (int y = 0; y < px; y++) for (int x = 0; x < px; x++) {
    uint32_t c = ink[strchr(signs, dots[y * px + x]) - signs]; uint8_t *o = (uint8_t *)s->pixels + y * s->pitch + x * 4;
    o[0] = c >> 24; o[1] = c >> 16; o[2] = c >> 8; o[3] = c;
  }
  return s;
}
// Every size goes along and the desktop takes the one it needs. Where a desktop has no such thing, nothing happens.
void hs_icon(SDL_Window *win) {
  SDL_Surface *s = draw(dots32, ink32, 32), *more[] = {draw(dots16, ink16, 16), draw(dots64, ink64, 64), draw(dots128, ink128, 128)};
  for (int i = 0; i < 3; i++) if (more[i]) { if (s) SDL_AddSurfaceAlternateImage(s, more[i]); SDL_DestroySurface(more[i]); }
  if (s) { SDL_SetWindowIcon(win, s); SDL_DestroySurface(s); }
}''')
    return "\n".join(out) + "\n"


def name(ink):
    """The whole name from tools/type/wordmark.txt, as one path in its own units."""
    d, right = "", 0
    for line in (ROOT / "tools/type/wordmark.txt").read_text().splitlines():
        if not line.startswith("@"):
            continue
        for word in line.split():
            if word[0] == "@":
                right = float(word[1:])
            elif word in ("p", "-p"):
                d += "Z" * bool(d) + "M"
                x = None
            elif x is None:
                x = float(word) + right
            else:
                d += f"{x:g} {word} "
                x = None
    return f'<path d="{d}Z" fill="{ink}" fill-rule="evenodd"/>'


def social():
    """What GitHub shows when someone shares the repository. It is uploaded by hand, in the repository's settings."""
    inside = lambda b, kind: f"data:image/{kind};base64,{base64.b64encode(b).decode()}"
    back = inside((ROOT / "docs/shots/qa-readme.png").read_bytes(), "png")
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 640"><defs>'
           '<linearGradient id="dim"><stop offset="0" stop-color="#17090f" stop-opacity=".94"/><stop offset=".45" stop-color="#17090f" stop-opacity=".78"/><stop offset=".85" stop-color="#17090f" stop-opacity="0"/></linearGradient></defs>'
           f'<image y="-110" width="1440" height="810" href="{back}"/><rect width="1280" height="640" fill="url(#dim)"/>'
           f'<image x="84" y="140" width="168" height="168" href="{inside(png(large(), 336), "png")}"/>'
           f'<g transform="translate(80 356) scale(1.22)">{name("#f6e6d2")}</g></svg>')
    shot = run("rsvg-convert", "--unlimited", "-w", "1280", "-h", "640", give=svg.encode())
    return run("magick", "png:-", "-strip", "-quality", "90", "-sampling-factor", "1x1", "jpg:-", give=shot)


def main():
    files = {"assets/icon.svg": large(), "assets/icon.icns": icns(), "assets/social.jpg": social(), "game/native/icon.c": window()}
    for px in (16, 32, 48, 64, 128, 256, 512):
        files[f"assets/icon/{px}.png"] = at(px)
    # A browser draws the .svg at 16 or 32 pixels in a tab, so it is the small one, with a lighter wall on dark tabs.
    files["site/icon.svg"] = small("<style>@media (prefers-color-scheme:dark){.wall{fill:#5a2036}}</style>")
    files["site/favicon.ico"] = ico((16, 32, 48))
    files["site/icon-180.png"] = png(large("full", .92), 180)  # for telephones, which round the corners themselves
    files["site/icon-192.png"], files["site/icon-512.png"] = at(192), at(512)
    files["site/icon-maskable.png"] = png(large("full", .72), 512)  # may be cut to a circle of 80%
    # Apple cuts its own corners and refuses an icon with anything clear in it.
    files["phone/ios/Assets.xcassets/AppIcon.appiconset/icon.png"] = run("magick", "png:-", "-alpha", "off", "-strip", "png24:-", give=png(large("full", .92), 1024))
    files["site/site.webmanifest"] = json.dumps({
        "name": "Bloodcraft", "short_name": "Bloodcraft", "start_url": "/", "display": "browser", "background_color": "#17090f", "theme_color": "#17090f",
        "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "/icon-maskable.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}, indent=2) + "\n"
    for path, what in files.items():
        to = ROOT / path
        to.parent.mkdir(parents=True, exist_ok=True)
        to.write_bytes(what.encode() if isinstance(what, str) else what)
        print(f"{len(what):8} {path}")


if __name__ == "__main__":
    main()
