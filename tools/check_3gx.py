#!/usr/bin/env python3
"""Check a 3gx the way Luma3DS' plugin loader does: run the file's own load function over
the loaded segments and compare its result with the checksum in the header.

usage: check_3gx.py plugin.3gx     (needs the "unicorn" package; exit status 1 if corrupted)
"""
import struct, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_SP

d = open(sys.argv[1], 'rb').read()
u32 = lambda o: struct.unpack_from('<I', d, o)[0]
image = b''.join(d[u32(o):u32(o) + u32(o + 12)] for o in (0x58, 0x5c, 0x60))   # code, rodata, data
func = d[u32(0x74):]
func = func[:next(i for i in range(0, 0x80, 4) if func[i:i + 4] == b'\x00\xf0\x20\xe3')]  # up to the NOP
mu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
mu.mem_map(0x07000000, 0x1000000); mu.mem_map(0x10000, 0x1000); mu.mem_map(0x20000, 0x2000)
mu.mem_write(0x07000100, image); mu.mem_write(0x10000, func)
for reg, v in ((UC_ARM_REG_R0, 0x07000100), (UC_ARM_REG_R1, 0x07000100 + len(image)), (UC_ARM_REG_R2, 0x21000),
               (UC_ARM_REG_SP, 0x21000), (UC_ARM_REG_LR, 0x10ff0)): mu.reg_write(reg, v)
mu.emu_start(0x10000, 0x10ff0)
got, want = mu.reg_read(UC_ARM_REG_R0), u32(0x34)
print(f'{sys.argv[1]}: header {want:#010x}, computed {got:#010x}:', 'OK' if got == want else 'CORRUPTED')
sys.exit(got != want)
