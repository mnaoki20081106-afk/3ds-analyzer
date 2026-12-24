#!/usr/bin/env python3
"""Convert a 3GX$0002 (Luma3DS / CTRPluginFramework) plugin to an ELF32 ARM file.

usage: 3gx2elf.py plugin.3gx out.elf [functions.txt]

functions.txt receives function starts recovered from the .ARM.exidx unwind
table (one hex address per line), which is far more reliable than prologue scans.
"""
import struct, sys

BASE = 0x07000100  # where Luma3DS' plugin loader maps the code segment

def parse(d):
    if d[:8] != b'3GX$0002':
        raise SystemExit('not a 3GX$0002 file')
    names = ('version reserved author_len author_off title_len title_off summary_len summary_off '
             'desc_len desc_off flags checksum').split()
    h = dict(zip(names, struct.unpack_from('<12I', d, 8)))
    ex = ('code_off rodata_off data_off code_size rodata_size data_size bss_size '
          'exe_load_func swap_save_func swap_load_func').split()
    h.update(zip(ex, struct.unpack_from('<10I', d, 0x58)))
    h['ntargets'], h['targets_off'], h['nsyms'], h['syms_off'], h['symnames_off'] = \
        struct.unpack_from('<5I', d, 0x80)
    return h

def prel31(word, pc):
    o = word & 0x7fffffff
    return pc + (o - 0x80000000 if o & 0x40000000 else o)

def find_exidx(img, code_end):
    """Longest run of 8-byte entries whose prel31 targets strictly increase inside code."""
    best = (0, 0, [])
    for phase in (0, 4):
        run, start, last = [], None, -1
        for o in range(phase, len(img) - 7, 8):
            w = struct.unpack_from('<I', img, o)[0]
            t = prel31(w, BASE + o) if w < 0x80000000 else -1
            if BASE <= t < code_end and t > last:
                if not run: start = o
                run.append(t); last = t
            else:
                if len(run) > best[0]: best = (len(run), start, run)
                run, last = [], -1
        if len(run) > best[0]: best = (len(run), start, run)
    return best

def main():
    d = open(sys.argv[1], 'rb').read()
    h = parse(d)
    for k, v in h.items(): print(f'{k:16}{v:#x}')
    code = d[h['code_off']:][:h['code_size']]
    ro = d[h['rodata_off']:][:h['rodata_size']]
    da = d[h['data_off']:][:h['data_size']]
    a_ro = BASE + len(code); a_da = a_ro + len(ro); a_bss = a_da + len(da)
    n, off, fns = find_exidx(code + ro + da, a_ro)
    print(f'exidx: {n} entries at {BASE + (off or 0):#x}')
    if len(sys.argv) > 3:
        open(sys.argv[3], 'w').write(''.join(f'{f:08x}\n' for f in fns))
    shstr = b'\0.text\0.rodata\0.data\0.bss\0.shstrtab\0'
    ehsz, phsz = 52, 32
    segs = [(b'.text', BASE, code, len(code), 5, 6), (b'.rodata', a_ro, ro, len(ro), 4, 2),
            (b'.data', a_da, da, len(da), 6, 3), (b'.bss', a_bss, b'', h['bss_size'], 6, 3)]
    off = ehsz + phsz * len(segs); ph = b''; body = b''; sh = bytes(40)
    for name, va, blob, msz, pf, sf in segs:
        ph += struct.pack('<8I', 1, off + len(body), va, va, len(blob), msz, pf, 4)
        sh += struct.pack('<10I', shstr.index(name + b'\0'), 8 if name == b'.bss' else 1, sf, va,
                          off + len(body), msz, 0, 0, 4, 0)
        body += blob
    sh += struct.pack('<10I', shstr.index(b'.shstrtab'), 3, 0, 0, off + len(body), len(shstr), 0, 0, 1, 0)
    body += shstr
    eh = b'\x7fELF\x01\x01\x01' + bytes(9) + struct.pack('<HHIIIIIHHHHHH', 2, 40, 1, BASE, ehsz,
        off + len(body), 0x05000000, ehsz, phsz, len(segs), 40, len(segs) + 2, len(segs) + 1)
    open(sys.argv[2], 'wb').write(eh + ph + body + sh)

main()
