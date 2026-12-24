#!/usr/bin/env python3
"""Find function starts and UTF-8 strings in the ELF made by 3gx2elf.py.

usage: find_seeds.py in.elf exidx_functions.txt out_functions.txt out_strings.txt
"""
import re, struct, sys

e = open(sys.argv[1], 'rb').read()
phoff = struct.unpack_from('<I', e, 28)[0]
seg = [struct.unpack_from('<8I', e, phoff + 32 * i) for i in range(4)]
B = seg[0][2]
img = b''.join(e[s[1]:s[1] + s[4]] for s in seg)
tend = B + seg[0][4]
rend = seg[1][2] + seg[1][4]
words = struct.unpack('<%dI' % (len(img) // 4), img[:len(img) // 4 * 4])
nt = seg[0][4] // 4

seeds = {int(x, 16) for x in open(sys.argv[2])}
bl = set()
for i in range(nt):
    x = words[i]
    if x >> 24 == 0xeb:
        o = x & 0xffffff
        t = B + 4 * i + 8 + 4 * (o - (1 << 24) if o >> 23 else o)
        if B <= t < tend: bl.add(t)
seeds |= bl
is_prologue = lambda x: x & 0xffff4000 == 0xe92d4000 or x == 0xe52de004
# pointers in .rodata/.data (vtables, callbacks, init arrays) and literal pools
for i, x in enumerate(words):
    if x & 3 == 0 and B <= x < tend:
        t = words[(x - B) // 4]
        if t >> 28 == 0xe and (i >= nt or is_prologue(t) or t == 0xe12fff1e): seeds.add(x)
# "push {..., lr}" straight after a return / branch / literal pool
for i in range(1, nt):
    if is_prologue(words[i]):
        p = words[i - 1]
        ret = p == 0xe12fff1e or p & 0xffff8000 == 0xe8bd8000 or p == 0xe49df004 or p >> 24 == 0xea
        if ret or p >> 28 != 0xe: seeds.add(B + 4 * i)
open(sys.argv[3], 'w').write(''.join(f'{s:08x}\n' for s in sorted(seeds)))

refs = {x for x in words if tend <= x < rend}
def text_at(a):
    o = a - B
    n = img.find(b'\0', o, o + 8192)
    if n <= o: return None
    try: s = img[o:n].decode('utf-8')
    except UnicodeDecodeError: return None
    # \x1b etc. are CTRPF colour escapes
    if any(ord(c) < 32 and c not in '\n\r\t\x18\x1b' or ord(c) == 0x7f for c in s): return None
    return s, n - o
strs, covered = {}, 0
for a in sorted(refs):
    t = text_at(a)
    if t and t[1] >= 3 and a >= covered:
        strs[a] = t[1] + 1; covered = a + t[1] + 1
open(sys.argv[4], 'w').write(''.join(f'{a:08x} {n}\n' for a, n in strs.items()))
print(f'{len(seeds)} functions ({len(bl)} from bl), {len(strs)} strings')
