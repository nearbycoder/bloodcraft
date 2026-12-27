#!/usr/bin/env python3
"""Draws every picture of plugins/assay from shapes and noise, with nothing but Python.

    python3 tools/assay_art.py [SHEET.png]    writes plugins/assay/textures/*.png, and all of them on one sheet to look at
"""
import math, os, random, struct, sys, zlib

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plugins/assay/textures")
N = 32


def png(path, w, h, px):
    raw = b"".join(b"\0" + bytes(px[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + part(b"IDAT", zlib.compress(raw, 9)) + part(b"IEND", b""))


def rgb(h): return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
def mix(a, b, k): k = min(1, max(0, k)); return tuple(x + (y - x) * k for x, y in zip(a, b))
def lit(c, k): return tuple(min(1, max(0, x * k)) for x in c)


class Art:
    def __init__(self, name):
        self.name, self.r = name, random.Random(name)
        self.p = [[(0, 0, 0, 0)] * N for _ in range(N)]
        self.grid = [[self.r.random() for _ in range(9)] for _ in range(9)]

    def noise(self, x, y, cells=8):
        """Smooth, and the same on opposite edges."""
        fx, fy = x / N * cells, y / N * cells
        x0, y0 = int(fx), int(fy)
        u, v = fx - x0, fy - y0
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        g = lambda a, b: self.grid[(b % cells) % 9][(a % cells) % 9]
        return (g(x0, y0) * (1 - u) + g(x0 + 1, y0) * u) * (1 - v) + (g(x0, y0 + 1) * (1 - u) + g(x0 + 1, y0 + 1) * u) * v

    def each(self, f):
        """`f(x, y)` gives a color, a color and an alpha, or None to leave a pixel."""
        for y in range(N):
            for x in range(N):
                c = f(x + .5, y + .5)
                if c is None: continue
                a = c[3] if len(c) > 3 else 1
                o = self.p[y][x]
                self.p[y][x] = (*mix(o[:3], c[:3], a if o[3] else 1), max(o[3], a))
        return self

    def shape(self, far, color, edge="140a10", glow=False):
        """Fills where `far(x, y)` is below 0, shaded as if raised, with a dark line around it."""
        c = rgb(color)
        def f(x, y):
            d = far(x, y)
            if d > .95: return None
            if d > 0: return (*(lit(c, 1.25) if glow else rgb(edge)), 1)
            lx, ly = far(x - 1, y) - far(x + 1, y), far(x, y - 1) - far(x, y + 1)
            return lit(c, 1 + (lx + ly) * -.22 + (self.noise(x, y) - .5) * .18)
        return self.each(f)

    def save(self):
        px = bytearray()
        for row in self.p:
            for r, g, b, a in row: px += bytes((int(r * 255 + .5), int(g * 255 + .5), int(b * 255 + .5), 255 if a > .5 else 0))
        png(f"{OUT}/{self.name}.png", N, N, px)
        DONE.append((self.name, px))


DONE = []


def line(x0, y0, x1, y1, r):
    def f(x, y):
        dx, dy = x1 - x0, y1 - y0
        t = min(1, max(0, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy + 1e-9)))
        return math.hypot(x - x0 - dx * t, y - y0 - dy * t) - r
    return f
def disc(cx, cy, r): return lambda x, y: math.hypot(x - cx, y - cy) - r
def ring(cx, cy, r, w): return lambda x, y: abs(math.hypot(x - cx, y - cy) - r) - w
def box(x0, y0, x1, y1, r=0):
    def f(x, y):
        dx, dy = abs(x - (x0 + x1) / 2) - (x1 - x0) / 2 + r, abs(y - (y0 + y1) / 2) - (y1 - y0) / 2 + r
        return math.hypot(max(dx, 0), max(dy, 0)) + min(max(dx, dy), 0) - r
    return f
def either(*fs): return lambda x, y: min(f(x, y) for f in fs)
def both(a, b): return lambda x, y: max(a(x, y), b(x, y))
def without(a, b): return lambda x, y: max(a(x, y), -b(x, y))
def poly(*pts):
    def f(x, y):
        d, inside = 1e9, False
        for i in range(len(pts)):
            (ax, ay), (bx, by) = pts[i], pts[i - 1]
            d = min(d, line(ax, ay, bx, by, 0)(x, y))
            if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax: inside = not inside
        return -d if inside else d
    return f


# ---- the two metals and what is built from them ----

def gloam(a):
    def f(x, y):
        n = a.noise(x, y) * .6 + a.noise(x, y, 4) * .4
        c = mix(rgb("1b1428"), rgb("3a2c56"), n)
        k = abs(a.noise(x + 5, y + 9, 5) - .5)
        return mix(c, rgb("57d8c8"), .55 * max(0, 1 - k * 26))
    return f


def cinder(a):
    def f(x, y):
        n = a.noise(x, y) * .6 + a.noise(x, y, 4) * .4
        c = mix(rgb("20100e"), rgb("55241a"), n)
        k = abs(a.noise(x + 3, y + 7, 5) - .5)
        return mix(c, mix(rgb("ff4a1c"), rgb("ffd070"), max(0, .6 - k * 14)), max(0, 1 - k * 17))
    return f


def framed(a, k=1.0, w=2):
    """Bevels the rim of a block."""
    def f(x, y):
        d = min(x, y, N - x, N - y)
        if d > w: return None
        c = a.p[int(y)][int(x)][:3]
        return lit(c, (1.45 if min(x, y) < min(N - x, N - y) else .5) * k)
    return a.each(f)


for metal, fill, hot in (("gloam", gloam, "57d8c8"), ("cinder", cinder, "ff9a3c")):
    a = Art(f"{metal}_block"); a.each(fill(a)); framed(a); a.save()
    a = Art(f"{metal}_brick"); a.each(fill(a))
    def joints(x, y, a=a, hot=hot):
        r = int(y // 8); u = (x + (8 if r % 2 else 0)) % 16
        if y % 8 < 1 or u < 1: return lit(mix(rgb("0a0608"), rgb(hot), .18), 1)
        if y % 8 < 2 or u < 2: return lit(a.p[int(y)][int(x)][:3], 1.4)
        return None
    a.each(joints); a.save()
    a = Art(f"{metal}_tile"); a.each(fill(a))
    def tile(x, y, a=a, hot=hot):
        d = abs((x + y) % 16 - 8), abs((x - y) % 16 - 8)
        if min(d) < .8: return rgb(hot) if max(d) > 7 else lit(rgb("0a0608"), 1)
        return lit(a.p[int(y)][int(x)][:3], 1.12 if (x + y) % 32 < 16 else .88)
    a.each(tile); a.save()
    a = Art(f"{metal}_lamp"); a.each(fill(a)); framed(a, 1, 4)
    def glow(x, y, a=a, hot=hot):
        d = max(abs(x - 16), abs(y - 16))
        if d > 11: return None
        if d > 10: return rgb("0a0608")
        return mix((1, 1, .94), rgb(hot), min(1, math.hypot(x - 16, y - 16) / 13 + a.noise(x, y) * .25))
    a.each(glow); a.save()
    a = Art(f"{metal}_glass")
    def pane(x, y, a=a, hot=hot):
        d = min(x, y, N - x, N - y)
        if d < 2: return lit(rgb(hot), .55 + a.noise(x, y) * .5)
        if abs(x - y) < 1.1 and 6 < x < 14 or abs(x - y + 5) < .9 and 5 < x < 9: return lit(rgb(hot), 1.3)
        return None
    a.each(pane); a.save()

# ---- the works ----

BRASS, WOOD = "c89a4a", "4a2c30"
a = Art("table_top")
a.each(lambda x, y: mix(rgb("2a1820"), rgb(WOOD), a.noise(x, y / 4)))
framed(a, 1, 2)
a.shape(ring(16, 16, 11, 1.1), BRASS).shape(ring(16, 16, 6.5, .7), BRASS)
for k in range(12):
    t = k * math.pi / 6
    a.shape(line(16 + math.cos(t) * 8, 16 + math.sin(t) * 8, 16 + math.cos(t) * 9.6, 16 + math.sin(t) * 9.6, .5), "ffe2a0")
a.shape(disc(16, 16, 3.4), "8af0dc", glow=True); a.save()
a = Art("table_side")
a.each(lambda x, y: mix(rgb("2a1820"), rgb(WOOD), a.noise(x / 4, y)))
framed(a)
a.shape(box(0, 0, 32, 5), BRASS)
for x0 in (3, 17):
    for y0 in (8, 19): a.shape(box(x0, y0, x0 + 12, y0 + 9, 1), "6a4038").shape(disc(x0 + 6, y0 + 4.5, 1.3), "ffe2a0")
a.save()

for k, (sun, rim) in enumerate((("ffb84a", "8a6040"), ("fff0b0", "a8a0b8"), ("b8f4ff", "3a2c56"))):
    a = Art(f"sunwell_{k + 1}_top")
    a.each(lambda x, y: lit(rgb(rim), .75 + a.noise(x, y) * .4)); framed(a, 1, 2)
    def dish(x, y, sun=sun):
        d = math.hypot(x - 16, y - 16)
        if d > 12.5: return None
        if d > 11.5: return rgb("140a10")
        return mix((1, 1, 1), mix(rgb(sun), lit(rgb(sun), .45), d / 12), min(1, d / 5 + .15 * math.sin(math.atan2(y - 16, x - 16) * 12)))
    a.each(dish); a.save()
    a = Art(f"sunwell_{k + 1}_side")
    a.each(lambda x, y: lit(rgb(rim), .6 + a.noise(x, y) * .4)); framed(a)
    for q in range(k + 1): a.shape(box(4, 24 - q * 6, 28, 27 - q * 6, 1), sun, glow=True)
    a.save()

for k, c in enumerate(("7ad0b8", "8aa8ff", "ff9ae0")):
    a = Art(f"relay_{k + 1}")
    a.each(lambda x, y: lit(rgb("3a2c3c"), .7 + a.noise(x, y) * .5)); framed(a)
    a.shape(ring(16, 16, 9, 1.8), BRASS)
    for t in range(4 + 2 * k): q = t * 2 * math.pi / (4 + 2 * k); a.shape(disc(16 + 9 * math.cos(q), 16 + 9 * math.sin(q), 1.7), c, glow=True)
    a.shape(disc(16, 16, 4), c, glow=True); a.save()

for k, (c, name) in enumerate((("d8b060", "mint"), ("ff8a5a", "grand_mint"))):
    a = Art(f"{name}_side"); (gloam if k else lambda q: (lambda x, y: mix(rgb("3a3038"), rgb("5c4c54"), q.noise(x, y))))
    a.each(gloam(a) if k else (lambda x, y: mix(rgb("3a3038"), rgb("6c5a60"), a.noise(x, y)))); framed(a)
    a.shape(box(6, 4, 26, 9, 1), c).shape(box(13, 9, 19, 16), "9a8a90").shape(box(8, 16, 24, 19, 1), c)
    a.shape(disc(16, 24, 4.2), "ffe2a0").shape(ring(16, 24, 2.2, .4), "a87830"); a.save()
    a = Art(f"{name}_top"); a.each(gloam(a) if k else (lambda x, y: mix(rgb("3a3038"), rgb("6c5a60"), a.noise(x, y)))); framed(a)
    a.shape(ring(16, 16, 10, 1.6), c)
    a.each(lambda x, y: lit(rgb("0a0608"), 1) if math.hypot(x - 16, y - 16) < 8 else None)
    a.shape(either(line(9, 16, 23, 16, .8), line(16, 9, 16, 23, .8)), "9a8a90"); a.save()

for k, c in enumerate(("ff8a3a", "ff4a5a", "e060ff")):
    a = Art(f"cinder_{k + 1}_block")
    def coal(x, y, a=a, c=c):
        n = a.noise(x, y, 6); e = abs(n - .5)
        return mix(lit(rgb("2a2024"), .7 + a.noise(x, y, 3) * .8), rgb(c), max(0, 1 - e * 9))
    a.each(coal); framed(a, 1, 1); a.save()
    a = Art(f"cinder_{k + 1}")
    a.shape(poly((8, 22), (6, 14), (12, 7), (20, 6), (26, 13), (25, 21), (17, 27)), "3a2c30")
    a.each(lambda x, y, c=c: rgb(c) if a.p[int(y)][int(x)][3] and abs(a.noise(x, y, 6) - .5) < .07 else None)
    a.shape(disc(16, 16, 2.6 + k * .8), c, glow=True); a.save()

# ---- things in the hand ----

for metal, c, hot in (("gloam", "4a3a70", "57d8c8"), ("cinder", "8a3a26", "ffb050")):
    a = Art(f"{metal}steel")
    a.shape(poly((4, 21), (9, 12), (24, 9), (28, 16), (23, 24), (8, 26)), c).shape(line(10, 14.5, 23.5, 11.8, .7), hot, glow=True); a.save()
    haft = lambda a: a.shape(line(6, 27, 20, 12, 1.4), "5a3a30").shape(line(6, 27, 9, 23.8, 1.8), hot)
    a = haft(Art(f"{metal}_pick")); a.shape(without(disc(13, 19, 16), either(disc(10, 22, 15.6), box(-9, 14, 8, 40), box(18, 24, 40, 60))), c); a.shape(disc(20.5, 11.5, 1.5), hot, glow=True); a.save()
    a = haft(Art(f"{metal}_maul")); a.shape(poly((11, 9), (19, 3), (29, 13), (22, 21)), c).shape(line(16, 7.5, 25, 16.5, .7), hot, glow=True); a.save()
    a = Art(f"{metal}_lance"); a.shape(line(4, 28, 21, 11, 1.2), "5a3a30").shape(poly((17, 11), (29, 3), (21, 15)), c).shape(line(20, 12, 27, 5, .5), hot, glow=True).shape(line(15, 13, 19, 17, 1.1), hot); a.save()
    a = Art(f"{metal}_blade"); a.shape(line(5, 27, 10, 22, 1.5), "5a3a30").shape(line(7, 18, 14, 25, 1.3), hot).shape(poly((11, 19), (23, 5), (28, 4), (27, 9), (13, 21)), c).shape(line(13, 19, 25, 6.5, .5), hot, glow=True); a.save()
    a = Art(f"{metal}_helm"); a.shape(without(both(disc(16, 17, 11), box(0, 0, 32, 24)), box(11, 17, 21, 32)), c).shape(line(16, 6.5, 16, 14, .8), hot, glow=True).shape(line(7, 16, 25, 16, .6), hot); a.save()
    a = Art(f"{metal}_plate"); a.shape(poly((5, 7), (11, 5), (16, 9), (21, 5), (27, 7), (28, 14), (23, 15), (23, 27), (9, 27), (9, 15), (4, 14)), c).shape(disc(16, 15, 2.4), hot, glow=True).shape(line(11, 22, 21, 22, .6), hot); a.save()
    a = Art(f"{metal}_greaves"); a.shape(poly((8, 5), (24, 5), (25, 27), (18, 27), (16, 14), (14, 27), (7, 27)), c).shape(line(9, 8, 23, 8, .7), hot, glow=True); a.save()
    a = Art(f"{metal}_boots"); a.shape(either(poly((6, 8), (13, 8), (13, 25), (3, 25), (3, 20), (6, 19)), poly((19, 8), (26, 8), (26, 19), (29, 20), (29, 25), (19, 25))), c).shape(either(line(4, 23, 12, 23, .6), line(20, 23, 28, 23, .6)), hot, glow=True); a.save()

a = Art("salt")
for x, y, r in ((10, 21, 5), (20, 22, 5.5), (15, 14, 5.5), (22, 13, 3)): a.shape(poly((x - r, y), (x - r * .3, y - r), (x + r, y - r * .4), (x + r * .5, y + r * .8), (x - r * .6, y + r * .7)), "c8f0e4")
a.save()

for k, c in enumerate(("9ad0c0", "7ac8ff", "ffd060", "ff7a6a", "d08aff")):
    a = Art(f"phial_{k + 1}")
    r = 6.6 + k * .7
    a.shape(either(disc(16, 20, r), box(13, 6, 19, 16)), "d8e8ea")
    a.shape(both(disc(16, 20, r - 1.8), box(0, 17 - k, 32, 32)), c, edge="6a7a80", glow=True)
    a.shape(box(12, 3.5, 20, 7, 1), BRASS).shape(disc(13, 16.5, 1), "ffffff"); a.save()

def charm(name, c, *parts):
    a = Art(name)
    a.shape(line(16, 1, 9, 8, .6), BRASS).shape(line(16, 1, 23, 8, .6), BRASS)
    a.shape(disc(16, 18, 11.5), BRASS).shape(disc(16, 18, 9.3), "241828")
    for p in parts: a.shape(p, c, edge="241828", glow=False)
    a.save()

charm("loft_charm", "e8f4ff", poly((9, 20), (12, 13), (17, 11), (16, 17)), poly((16, 17), (20, 11), (23, 14), (22, 21), (17, 23)))
charm("stride_charm", "ffe08a", line(10, 22, 15, 18, 1.2), line(10, 17, 17, 13, 1.2), line(15, 24, 22, 17, 1.2))
charm("ledge_charm", "b8f08a", poly((9, 24), (9, 21), (13, 21), (13, 17), (17, 17), (17, 13), (23, 13), (23, 24)))
charm("reed_charm", "6ac8ff", line(9, 21, 13, 19, 1), line(13, 19, 18, 21, 1), line(18, 21, 23, 19, 1), line(16, 17, 16, 11, 1.1), line(16, 14, 20, 11, .9))
charm("lode_charm", "ff6a6a", without(both(disc(16, 16, 6.4), box(0, 0, 32, 40)), either(disc(16, 16, 3), box(13, 16, 19, 40))), box(9.6, 16, 13, 23), box(19, 16, 22.4, 23))
charm("calm_charm", "d0a0ff", ring(16, 18, 6, 1), disc(16, 18, 2.4))
charm("mender_charm", "7af0a0", box(14, 12, 18, 24), box(10, 16, 22, 20))

a = Art("swayrod")
a.shape(line(5, 28, 21, 11, 1.5), "6a4a3a").shape(ring(23, 9, 5, 1.1), BRASS).shape(disc(23, 9, 2.6), "8af0dc", glow=True).shape(line(5, 28, 8, 25, 2), BRASS); a.save()
a = Art("burst_rod")
a.shape(line(5, 28, 20, 12, 1.5), "3a2c30").shape(poly((17, 10), (22, 3), (29, 9), (22, 15)), "ff6a2a", glow=True).shape(line(5, 28, 8, 25, 2), "ffb050").shape(line(13, 17, 17, 21, 1), "ffb050"); a.save()

if len(sys.argv) > 1:
    per, z = 12, 3
    rows = (len(DONE) + per - 1) // per
    w, h = per * (N * z + 6), rows * (N * z + 6)
    px = bytearray(b"\x5a\x4a\x52\xff" * (w * h))
    for i, (_n, p) in enumerate(DONE):
        ox, oy = i % per * (N * z + 6) + 3, i // per * (N * z + 6) + 3
        for y in range(N * z):
            for x in range(N * z):
                q = (y // z * N + x // z) * 4
                if p[q + 3]: o = ((oy + y) * w + ox + x) * 4; px[o:o + 4] = p[q:q + 4]
    png(sys.argv[1], w, h, px)
print(len(DONE), "pictures")
