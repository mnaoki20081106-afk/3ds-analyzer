#!/usr/bin/env python3
"""Turn an assembly routine into an Action Replay code.

usage: routine.py SOURCE.s CAVE COUNTER HOOK=ORIGINAL:SYMBOL[:bl] ... [key:MASK=ADDRESS:VALUE ...]

The routine is written to CAVE (must be zero in the game) once, then the hooks
are placed about a second later. Writes go through the data cache, so a hook set in the
same frame could run before the routine itself has reached memory.
key: while the hooks are in place, VALUE is written to ADDRESS every frame that the
keys in MASK are held (read by the plugin, so ZL 4000 / ZR 8000 always work).
COUNTER is an unused word in the game's data that times this.
Prints the ON lines, then the OFF lines (hooks back to the original).
"""
import pathlib
import struct
import subprocess
import sys
import tempfile

WAIT = 60


def build(src, cave):
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        subprocess.run(['clang', '--target=armv6-none-eabi', '-mfloat-abi=hard', '-c', src, '-o', t / 'o'], check=True)
        # game functions: "@ extern NAME ADDRESS" lines in the source
        ext = ['--defsym=' + '='.join(l.split()[2:4]) for l in open(src) if l.startswith('@ extern ')]
        subprocess.run(['ld.lld', f'-Ttext={cave:#x}', *ext, t / 'o', '-o', t / 'e'], check=True)
        subprocess.run(['llvm-objcopy', '-O', 'binary', '-j', '.text', t / 'e', t / 'b'], check=True)
        names = {}
        for l in subprocess.run(['llvm-nm', t / 'e'], check=True, capture_output=True, text=True).stdout.splitlines():
            a, _, n = l.split()
            names[n] = int(a, 16)
        return (t / 'b').read_bytes(), names


def main():
    src, cave, counter = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3], 16)
    code, names = build(src, cave)
    code += bytes(-len(code) % 4)
    words = struct.unpack(f'<{len(code) // 4}I', code)
    hooks, keys = [], []
    for h in sys.argv[4:]:
        at, rest = h.split('=')
        if at.startswith('key:'):
            keys.append((int(at[4:], 16), *(int(x, 16) for x in rest.split(':'))))
            continue
        orig, sym, *kind = rest.split(':')
        at = int(at, 16)
        op = 0xEB000000 if kind == ['bl'] else 0xEA000000
        hooks.append((at, int(orig, 16), op | (names[sym] - at - 8 >> 2) & 0xFFFFFF))
    guard = [f'{0x50000000 | a:08X} {o:08X}' for a, o, _ in hooks]
    end = ['D2000000 00000000']
    on = guard + [f'{0x50000000 | cave:08X} 00000000']
    on += [f'{cave + 4 * i:08X} {w:08X}' for i, w in enumerate(words)] + end
    on += guard + [f'{0x50000000 | cave:08X} {words[0]:08X}', f'D9000000 {counter:08X}',
                   'D4000000 00000001', f'D6000000 {counter:08X}'] + end
    on += guard + [f'{0x50000000 | cave:08X} {words[0]:08X}', f'{0x40000000 | counter:08X} {WAIT:08X}']
    on += [f'{a:08X} {n:08X}' for a, _, n in hooks] + end
    for mask, a, v in keys:
        on += [f'{0x50000000 | at:08X} {n:08X}' for at, _, n in hooks]
        on += [f'DD000000 {mask:08X}', f'{a:08X} {v:08X}'] + end
    off = []
    for a, o, n in hooks:
        off += [f'{0x50000000 | a:08X} {n:08X}', f'{a:08X} {o:08X}'] + end
    print('\n'.join(on), '\n', sep='\n')
    print('\n'.join(off))


main()
