#!/usr/bin/env python3
"""Shows every interface icon, large and at the sizes it is used at: sheet.py TYPE.c OUT.pgm"""
import base64, re, struct, sys, zlib
raw = base64.b64decode(''.join(re.findall(r'^"([A-Za-z0-9+/=]*)"', open(sys.argv[1]).read(), re.M)))
b = zlib.decompressobj(31).decompress(raw)
n, kn, W, H = struct.unpack_from('<4H', b); at = 8 + 16; icons = []
for i in range(n):
    f, _, code, adv, l, t, x, y, w, h = struct.unpack_from('<BBHhhhHHHH', b, at); at += 18
    if f == 2: icons.append((code, x, y, w, h))
px = bytearray(b[-W * H:])
for y in range(H):
    for x in range(1, W): px[y * W + x] = (px[y * W + x] + px[y * W + x - 1]) & 255
icons.sort(); cols = 13; CW, CH = 150, 130; rows = (len(icons) + cols - 1) // cols; ow, oh = cols * CW, rows * CH; out = bytearray([232]) * (ow * oh)
def draw(ic, ox, oy, size):
    _, gx, gy, w, h = ic; k = 56 / size
    for y in range(int(h / k)):
        for x in range(int(w / k)):
            v = 0
            for s in (.25, .75):
                for r in (.25, .75):
                    u, q = (x + s) * k - .5, (y + r) * k - .5; i, j = max(int(u), 0), max(int(q), 0); a, c = u - i, q - j
                    p = lambda X, Y: px[(gy + min(Y, h - 1)) * W + gx + min(X, w - 1)]
                    d = (p(i, j) * (1 - a) + p(i + 1, j) * a) * (1 - c) + (p(i, j + 1) * (1 - a) + p(i + 1, j + 1) * a) * c
                    v += min(max((d / 255 - .5) * 10 / k + .5, 0), 1)
            o = (oy + y) * ow + ox + x; out[o] = int(out[o] * (1 - v / 4) + 34 * v / 4)
for i, ic in enumerate(icons):
    x, y = i % cols * CW, i // cols * CH; draw(ic, x + 4, y + 8, 80); draw(ic, x + 104, y + 10, 28); draw(ic, x + 106, y + 52, 21); draw(ic, x + 108, y + 84, 16)
open(sys.argv[2], 'wb').write(b'P5 %d %d 255\n' % (ow, oh) + bytes(out))
