#!/usr/bin/env python3
"""Makes small_font.h: the 10 x 11 Japanese characters of the watchpoint / breakpoint screens.

make_font.py mplus_j10r.pcf.gz      (Debian/Ubuntu package xfonts-mplus; M+ BITMAP FONTS, free to use,
                                     change and redistribute, (c) coz@users.osdn.me)
Only the characters of the strings in watch.c are taken, so run it again after changing them.
"""
import gzip, os, re, struct, sys
here = os.path.dirname(os.path.abspath(__file__))
d = gzip.open(sys.argv[1]).read()
tables = {t: (f, o) for t, f, s, o in struct.iter_unpack('<4I', d[8:8 + 16 * struct.unpack_from('<I', d, 4)[0]])}
def table(kind):
    f, o = tables[kind]
    assert struct.unpack_from('<I', d, o)[0] == f
    return f, o + 4, '>' if f & 4 else '<'
f, o, e = table(32)                                                 # character -> glyph
lo, hi, top, bottom, _ = struct.unpack_from(e + '5H', d, o)
def glyph(c):
    b = c.encode('iso2022_jp')
    assert b[:3] == b'\x1b$B' and lo <= b[4] <= hi and top <= b[3] <= bottom, c
    i = struct.unpack_from(e + 'H', d, o + 10 + 2 * ((b[3] - top) * (hi - lo + 1) + b[4] - lo))[0]
    assert i != 0xffff, c
    return i
f8, o8, e8 = table(8)                                               # bitmaps
count = struct.unpack_from(e8 + 'I', d, o8)[0]
bits = o8 + 4 + 4 * count + 16
pad, order, unit = 1 << (f8 & 3), f8 >> 3 & 1, 1 << (f8 >> 4 & 3)
fm, om, em = table(4)                                               # sizes
def rows(c):
    i = glyph(c)
    if fm & 0x100:
        left, right, _, up, down = (v - 128 for v in d[om + 2 + 5 * i:om + 7 + 5 * i])
    else:
        left, right, _, up, down, _ = struct.unpack_from(em + '6h', d, om + 4 + 12 * i)
    start = bits + struct.unpack_from(e8 + 'I', d, o8 + 4 + 4 * i)[0]
    width = right - left; stride = ((width + 7) // 8 + pad - 1) // pad * pad
    out = [0] * 11
    for y in range(up + down):
        b = d[start + y * stride:start + (y + 1) * stride]
        if order != (f8 >> 2 & 1) and unit > 1:
            b = b''.join(b[k:k + unit][::-1] for k in range(0, len(b), unit))
        v = 0
        for x in range(width):
            v |= (b[x >> 3] >> (7 - (x & 7) if order else x & 7) & 1) << (x + left)
        if v: out[9 - up + y] = v
    return out
source = open(here + '/watch.c').read()
source = re.sub(r'/\*.*?\*/', '', source, flags=re.S)
chars = sorted({c for s in re.findall(r'"((?:[^"\\]|\\.)*)"', source) for c in s if ord(c) > 0x7f})
with open(here + '/small_font.h', 'w') as out:
    out.write('/* made by make_font.py from M+ BITMAP FONTS (mplus_j10r); bit 0 = left */\n'
              'static const struct { u16 code, row[11]; } small_font[] = {\n')
    for c in chars:
        out.write('    {0x%04x, {%s}}, /* %s */\n' % (ord(c), ', '.join('0x%x' % r for r in rows(c)), c))
    out.write('};\n')
print(len(chars), 'characters')
