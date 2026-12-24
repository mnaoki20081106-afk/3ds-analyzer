#!/usr/bin/env python3
"""Decompress a 3DS code.bin and print where it is loaded.

usage: python3 -I uncompress_code.py code.bin extheader.bin OUT.bin
address in the game = offset in OUT.bin + 0x100000 (the text address printed here)
"""
import struct, sys

def uncompress(b):
    """backward LZSS: read from the end, footer = header size and compressed size, bytes added"""
    size, add = struct.unpack('<II', b[-8:])
    out = bytearray(b) + bytes(add)
    src, stop, dst = len(b) - (size >> 24), len(b) - (size & 0xffffff), len(out)
    while src > stop:
        src -= 1
        flags = out[src]
        for i in range(8):
            if src <= stop: break
            if flags & 0x80 >> i:
                src -= 2
                v = out[src] | out[src + 1] << 8
                for _ in range((v >> 12) + 3):
                    dst -= 1
                    out[dst] = out[dst + (v & 0xfff) + 3]
            else:
                src -= 1; dst -= 1
                out[dst] = out[src]
    return bytes(out)

if __name__ == '__main__':
    code, header = (open(p, 'rb').read() for p in sys.argv[1:3])
    segments = [struct.unpack_from('<3I', header, o) for o in (0x10, 0x20, 0x30)]
    size = sum(pages * 0x1000 for _, pages, _ in segments)
    if header[0xd] & 1 and len(code) != size: code = uncompress(code)
    assert len(code) == size, f'size {len(code):#x}, expected {size:#x}: not a matching pair?'
    open(sys.argv[3], 'wb').write(code)
    print('title ID %016X' % struct.unpack_from('<Q', header, 0x200))
    for name, (addr, pages, used) in zip(('text', 'rodata', 'data'), segments):
        print(f'{name:7}{addr:#010x} - {addr + used:#010x}')
