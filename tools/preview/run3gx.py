"""Run a 3gx without a game or an emulator, and read what it draws.

Only what a CTRPluginFramework plugin needs to open its menu is implemented: loading (the same
layout as the 3GX loaders of Luma3DS and Azahar), threads, events, a few services, the SD card (a folder) and the
two screens. The plugin's own code draws, so the pictures are the plugin's, not an imitation.
"""
import ctypes, io, mmap, os, pickle, shutil, struct, sys, time
import numpy as np
try: import unicorn
except ImportError: sys.path.append(os.path.join(os.environ.get('RE_HOME', os.path.expanduser('~/re')), 'lib'))   # setup.sh puts it there
from unicorn import *
from unicorn.arm_const import *

EXE, HEAP, LINEAR, FONT_VA, VRAM = 0x07000000, 0x06000000, 0x14000000, 0x18000000, 0x1F000000
TEXT, TEXT_SIZE = 0x00100000, 0x00900000
TLS, GSP_VA = 0x1FF82000, 0x10002000
REGION = (5 << 20, 2 << 20, 10 << 20, 5 << 20)
TIMEOUT, NOT_FOUND, BAD_HANDLE = 0x09401BFE, 0xD88007FA, 0xD8E007F7
FS_NOT_FOUND, FS_EXISTS = 0xC8804478, 0xC82044BE
TICKS = 268111856
R = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6]
KEYS = dict(A=0, B=1, SELECT=2, START=3, RIGHT=4, LEFT=5, UP=6, DOWN=7, R=8, L=9, X=10, Y=11, ZL=14, ZR=15)
page = lambda n: n + 0xFFF & ~0xFFF


class PluginError(Exception): pass


class Obj:
    def __init__(self, kind, **kw):
        self.kind, self.__dict__ = kind, {'kind': kind, **kw}


class Thread(Obj):
    def __init__(self, tid, prio, tls):
        super().__init__('thread', tid=tid, prio=prio, tls=tls, ctx=None, state='ready', wake=None,
                         waits=(), all=False, multi=False, arb=None, result=None, seq=0)


def fork(job, *args):
    """run job(*args) in a copy of this process, the emulated plugin included; returns a function that waits for the result"""
    rd, wr = os.pipe()
    pid = os.fork()
    if not pid:
        try: out = True, job(*args)
        except BaseException as e: out = False, e if isinstance(e, PluginError) else PluginError(f'{type(e).__name__}: {e}')
        with open(wr, 'wb') as f: pickle.dump(out, f)
        os._exit(0)
    os.close(wr)
    def wait():
        with open(rd, 'rb') as f: ok, out = pickle.load(f)
        os.waitpid(pid, 0)
        if not ok: raise out
        return out
    return wait


def u32s(b): return struct.unpack(f'<{len(b) // 4}I', b)


class Runner:
    def __init__(self, path, font, sd, title_id=0, verbose=False):
        self.verbose, self.sd, self.tid64 = verbose, os.path.abspath(sd), title_id
        self.uc = uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        uc.ctl_set_cpu_model(UC_CPU_ARM_11MPCORE)
        self.regions, self.keep, self.next_pa = [], [], 0x20000000
        self.handles, self.next_handle, self.threads, self.now, self.seq = {}, 0x10, [], 0, 0
        self.cur, self.buttons, self.touch, self.frame, self.unknown, self.stop = None, 0, None, 0, set(), None
        self.heap_next, self.linear_next, self.log_lines = 0x08000000, LINEAR, []
        self.frozen = None                                                # set: the plugin's clocks stand still
        self.shown, self.gsp = {0: None, 1: None}, None
        self.plugin_path = f'/luma/plugins/{title_id:016X}/plugin.3gx'
        self.load(path)
        self.map(TEXT, TEXT_SIZE); self.map(0x0FF00000, 0x100000); self.map(VRAM, 0x600000)
        self.map(0x1FF80000, 0x2000); self.map(TLS, 0x40000)
        self.map(0x90100000, 0x500000, alias=False)                       # GPU and LCD registers, all idle
        self.wr(0x1FF80002, bytes([57, 2, 0, 0, 0, 0]) ); self.w32(0x1FF80040, 0x04000000, 0, 0)
        self.wr(0x1FF80060, bytes([57, 2, 0, 0]))
        self.wr(0x1FF81000, bytes(0x20)); self.wr(0x1FF81066, b'\3')      # Wi-Fi: strongest
        ms = 3976214400000 + 12 * 3600000                                 # fixed clock: 2026-01-01 12:00
        for k in (0x20, 0x40): self.wr(0x1FF81000 + k, struct.pack('<QQQ', ms, 0, TICKS))
        self.load_font(font)
        self.fake_game()
        self.hid = self.shared(0x1000); self.gspmem = self.shared(0x1000); self.irmem = self.shared(0x1000)
        self.gsp_event = Obj('event', set=False, sticky=False)
        uc.hook_add(UC_HOOK_INTR, self.on_intr)
        uc.hook_add(UC_HOOK_MEM_INVALID, self.on_bad_mem)
        # user-mode VFP
        uc.reg_write(UC_ARM_REG_C1_C0_2, 0xF << 20); uc.reg_write(UC_ARM_REG_FPEXC, 1 << 30)
        self.blank = uc.context_save()
        self.main = self.new_thread(0x30, EXE + 0x100, 0, 0x0FFF0000)
        self.main.game = True
        sp = 0x0FFF0000 - 0x40
        self.boot(sp)

    # ---- memory
    def map(self, va, size, buf=None, alias=True):
        size = page(size)
        if buf is None:
            buf = mmap.mmap(-1, size, mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS)
            self.keep.append(buf)
            buf = ctypes.addressof(ctypes.c_char.from_buffer(buf))
        self.uc.mem_map_ptr(va, size, UC_PROT_ALL, buf)
        pa = 0
        if alias:
            pa = self.next_pa
            self.next_pa += size
            self.uc.mem_map_ptr(pa | 0x80000000, size, UC_PROT_ALL, buf)
        self.regions.append((va, size, pa, buf))
        self.regions.sort()
        return buf

    def unmap(self, va, size):
        self.uc.mem_unmap(va, page(size))
        self.regions = [r for r in self.regions if r[0] != va]

    def region(self, va): return next((r for r in self.regions if r[0] <= va < r[0] + r[1]), None)
    def rd(self, a, n): return bytes(self.uc.mem_read(a, n))
    def wr(self, a, b): self.uc.mem_write(a, bytes(b))
    def r32(self, a): return struct.unpack('<I', self.rd(a, 4))[0]
    def w32(self, a, *v): self.wr(a, struct.pack(f'<{len(v)}I', *(x & 0xFFFFFFFF for x in v)))
    def cstr(self, a, n=0x400): return self.rd(a, n).split(b'\0')[0]

    def shared(self, size):
        buf = mmap.mmap(-1, page(size), mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS)
        self.keep.append(buf)
        return Obj('shm', size=page(size), buf=ctypes.addressof(ctypes.c_char.from_buffer(buf)), mem=buf, va=None)

    def log(self, *a):
        self.log_lines.append(' '.join(map(str, a)))
        if self.verbose: print('  ', *a, file=sys.stderr)

    # ---- loading (Azahar: FileSys::Plugin3GXLoader)
    def load(self, path):
        d = self.file = open(path, 'rb').read()
        if d[:8] not in (b'3GX$0002', b'3GX$0003'): raise PluginError('not a 3gx file (or an outdated one)')
        w = lambda o: struct.unpack_from('<I', d, o)[0]
        text = lambda n, o: d[w(o):w(o) + w(n)].split(b'\0')[0].decode('utf-8', 'replace') if w(o) else ''
        self.info = dict(author=text(0x10, 0x14), title=text(0x18, 0x1C), summary=text(0x20, 0x24),
                         description=text(0x28, 0x2C), version='.'.join(str(w(8) >> s & 255) for s in (24, 16, 8)))
        flags = w(0x30)
        targets = [w(w(0x84) + 4 * i) for i in range(w(0x80))]
        targets = [t for t in targets if t]
        if not self.tid64: self.tid64 = 0x0004000000000000 | (targets[0] if targets else 0x100)
        if targets and self.tid64 & 0xFFFFFFFF not in targets: raise PluginError('the plugin is not for this title ID')
        self.info['targets'] = [f'{0x0004000000000000 | t:016X}' for t in targets]
        self.image = image = b''.join(d[w(o):w(o) + w(o + 12)] for o in (0x58, 0x5C, 0x60))
        self.exe_size = page(0x100 + len(image) + w(0x70) + 1)
        self.heap_size = REGION[flags >> 2 & 3] - self.exe_size - 0x1000
        if self.heap_size <= 0: raise PluginError('the plugin does not fit in its MemorySize')
        self.map(EXE, self.exe_size); self.map(HEAP, self.heap_size)
        self.map(EXE - 0x1000, 0x1000)                                    # boot loader page
        # PluginHeader: magic, version, heapVA, heapSize, exeSize, isDefaultPlugin, event, reply; 0x30: built-in data file
        self.w32(EXE, 0x24584733, w(8), HEAP, self.heap_size, self.exe_size, 0, EXE - 4, EXE - 8)
        if d[7:8] == b'3' and w(0x94):
            self.w32(EXE + 0x30, self.handle(Obj('file', f=io.BytesIO(d[w(0x94):w(0x94) + w(0x98)]))))
        self.wr(EXE + 0x100, image)
        self.check = None
        if flags & 1 and w(0x74):
            f = d[w(0x74):w(0x74) + 0x80]
            end = next((i for i in range(0, 0x80, 4) if f[i:i + 4] == b'\0\xF0\x20\xE3'), 0x80)
            self.check = f[:end], d[0x38:0x48], w(0x34)

    def boot(self, sp):
        """the boot loader's checksum test, then the plugin's entry point on the game's main thread"""
        uc = self.uc
        if self.check:
            code, args, want = self.check
            at = EXE - 0x1000
            self.wr(at, code + b'\x1E\xFF\x2F\xE1'); self.wr(at + 0x100, args)
            for r, v in zip(R, (EXE + 0x100, EXE + 0x100 + len(self.image), at + 0x100)): uc.reg_write(r, v)
            uc.reg_write(UC_ARM_REG_SP, sp); uc.reg_write(UC_ARM_REG_LR, at + 0xF00)
            uc.emu_start(at, at + 0xF00)
            if uc.reg_read(UC_ARM_REG_R0) != want: raise PluginError('checksum mismatch: "This plugin file is corrupted"')
        uc.context_restore(self.main.ctx)
        self.w32(sp, TEXT, TEXT + 4)                                      # [sp]: address of the saved instructions
        self.w32(TEXT, 0xE320F000, 0xE320F000)
        uc.reg_write(UC_ARM_REG_SP, sp); uc.reg_write(UC_ARM_REG_LR, self.game_start)
        self.main.ctx = uc.context_save()

    def load_font(self, font):
        """APT:GetSharedFont: absolute pointers, as after the relocation by APT"""
        f = bytearray(font)
        if f[:4] in (b'CFNT', b'CFNU'): f = bytearray(0x80) + f
        base = FONT_VA + 0x80
        p = 0x80 + 0x14
        g = lambda o: struct.unpack_from('<I', f, o)[0]
        old = 0
        if f[0x80:0x84] == b'CFNU':                                       # dumped from RAM: pointers already absolute
            old = g(p + 0x10) - 0x3C
        def fix(o):
            if g(o): struct.pack_into('<I', f, o, g(o) - old + base)
        blocks, o = g(0x80 + 0x10), p
        for _ in range(blocks):
            kind, size = bytes(f[o:o + 4]), g(o + 4)
            for k in {b'FINF': (0x10, 0x14, 0x18), b'TGLP': (0x1C,), b'CWDH': (0xC,), b'CMAP': (0x10,)}.get(kind, ()): fix(o + k)
            o += size
        f[0x80:0x84] = b'CFNU'
        struct.pack_into('<3I', f, 0, 2, 1, len(f) - 0x80)
        self.font = bytes(f)
        self.map(FONT_VA, len(f)); self.wr(FONT_VA, f)
        self.font_shm = Obj('shm', size=page(len(f)), buf=None, mem=None, va=FONT_VA)

    def fake_game(self):
        """the few SDK functions CTRPluginFramework looks for in the game's code, and a loop"""
        reg = TEXT + 0x1000                                               # GSPGPU:RegisterInterruptRelayQueue
        self.w32(reg, 0xE92D4070, 0xE1A06003, 0xE59D5010, 0xEE1D3F70, 0xE2834080, 0xE59F3034, 0xE3A0C000, 0xE584100C,
                 0xE9841004, 0xE5843000, 0xE5900000, 0xEF000032, 0xE2101102, 0x4A000004, 0xE5940008, 0xE5850000,
                 0xE5940010, 0xE5860000, 0xE5940004, 0xE8BD8070, 0x00130042)
        self.w32(TEXT + 0x2000, 0xE3A03201, 0xE3A02001, 0xE3A01000, 0xE5940004, 0xEF00001F, 0xE12FFF1E)
        swap = TEXT + 0x2100                                              # the SDK's "set frame buffer", also hooked
        self.w32(swap, 0xE92D5FF0, 0xEF0000FA, 0xEA000004, 0xE1833000, 0xE2044CFF, 0xE3C33CFF, 0xE1833004, 0xE1824F93,
                 0xE8BD9FF0)
        self.game_start = s = TEXT + 0x3000
        data = TEXT + 0x3800
        bl = lambda at, to: 0xEB000000 | (to - at - 8 >> 2) & 0xFFFFFF
        # register for GSP events (svc FC gives the arguments), then every frame: wait (FD), swap both screens (FB)
        self.w32(s, 0xEF0000FC, 0xE24DD010, 0xE58D3000, 0xE59F3014, bl(s + 0x10, reg),
                 0xEF0000FD, 0xE3A00000, 0xEF0000FB, bl(s + 0x20, swap), 0xEA000000, data,
                 0xE3A00001, 0xEF0000FB, bl(s + 0x34, swap), 0xEAFFFFF5)
        self.game_data = data

    # ---- objects and threads
    def handle(self, o):
        self.next_handle += 1
        self.handles[self.next_handle] = o
        return self.next_handle

    def get(self, h):
        return self.cur if h == 0xFFFF8000 else self.handles.get(h)

    def new_thread(self, prio, entry, arg, sp):
        tls = TLS + 0x200 * (len(self.threads))
        t = Thread(len(self.threads) + 1, prio, tls)
        t.game = t.locked = False
        saved = self.uc.context_save()
        self.uc.context_restore(self.blank)
        w = self.uc.reg_write
        w(UC_ARM_REG_CPSR, 0x30 if entry & 1 else 0x10)
        w(UC_ARM_REG_C13_C0_3, tls); w(UC_ARM_REG_R0, arg); w(UC_ARM_REG_SP, sp & ~7)
        w(UC_ARM_REG_LR, 0); w(UC_ARM_REG_PC, entry); w(UC_ARM_REG_FPSCR, 0x03C00000)
        t.ctx = self.uc.context_save()
        self.uc.context_restore(saved)
        self.threads.append(t)
        return t

    def ready(self, o, t):
        k = o.kind
        if k in ('event', 'timer'): return o.set
        if k == 'mutex': return o.owner in (None, t)
        if k == 'semaphore': return o.count > 0
        if k == 'thread': return o.state == 'dead'
        return True

    def take(self, o, t):
        if o.kind in ('event', 'timer') and not o.sticky: o.set = False
        elif o.kind == 'mutex': o.owner, o.depth = t, o.depth + 1
        elif o.kind == 'semaphore': o.count -= 1

    def try_wake(self, t):
        ok = [self.ready(o, t) for o in t.waits]
        if not (all(ok) if t.all else any(ok)): return False
        if t.all:
            for o in t.waits: self.take(o, t)
            i = 0
        else:
            i = ok.index(True)
            self.take(t.waits[i], t)
        self.finish(t, 0, i)
        return True

    def finish(self, t, res, idx=None):
        t.state, t.wake, t.waits, t.arb = 'ready', None, (), None
        self.seq += 1
        t.seq = self.seq
        t.result = (res, idx if t.multi else None)

    def block(self, waits, all_, ns, multi=False):
        t = self.cur
        t.waits, t.all, t.multi, t.state = waits, all_, multi, 'wait'
        t.wake = None if ns < 0 else self.now + ns
        self.yielded = True
        if not self.try_wake(t) and ns == 0: self.finish(t, TIMEOUT, 0xFFFFFFFF)

    def on_bad_mem(self, uc, access, addr, size, value, _):
        self.stop = f'invalid memory access at {addr:#010x} from {uc.reg_read(UC_ARM_REG_PC):#010x} ' \
                    f'(lr {uc.reg_read(UC_ARM_REG_LR):#010x})'
        return False

    slice_us = 100000
    def finish_strex(self):
        """a timeout can stop unicorn after a STREX has stored but before PC moves on: do not store twice"""
        uc = self.uc
        if uc.reg_read(UC_ARM_REG_CPSR) >> 5 & 1: return
        pc = uc.reg_read(UC_ARM_REG_PC)
        w = self.r32(pc)
        if w & 0x0FF00FF0 != 0x01800F90: return
        reg = lambda i: uc.reg_read(UC_ARM_REG_R0 + i)
        if self.r32(reg(w >> 16 & 15)) == reg(w & 15):
            uc.reg_write(UC_ARM_REG_R0 + (w >> 12 & 15), 0)
            uc.reg_write(UC_ARM_REG_PC, pc + 4)

    def run(self, until, limit=60):
        """run until until() is true (checked once per frame); limit: seconds of the plugin's time"""
        end, wall = self.now + int(limit * 1e9), time.time()
        next_frame = getattr(self, 'next_frame', 0)
        while True:
            for t in self.threads:
                if t.state == 'wait' and t.waits: self.try_wake(t)
            ready = [t for t in self.threads if t.state == 'ready' and not t.locked]
            if self.now >= next_frame:
                next_frame += 16666667
                self.next_frame = next_frame
                self.vblank()
                if until(): return True
                if self.now > end or time.time() - wall > 180: return False
                continue
            if not ready:
                times = [t.wake for t in self.threads if t.wake is not None and t.state == 'wait'] + [next_frame]
                self.now = max(self.now, min(times))
                for t in self.threads:
                    if t.state == 'wait' and t.wake is not None and t.wake <= self.now:
                        self.finish(t, 0 if t.arb is None and not t.waits else TIMEOUT, 0xFFFFFFFF)
                continue
            t = min(ready, key=lambda t: (t.prio, t.seq))
            self.cur = t
            uc = self.uc
            uc.context_restore(t.ctx)
            if t.result:
                uc.reg_write(UC_ARM_REG_R0, t.result[0])
                if t.result[1] is not None: uc.reg_write(UC_ARM_REG_R1, t.result[1])
                t.result = None
            pc, thumb = uc.reg_read(UC_ARM_REG_PC), uc.reg_read(UC_ARM_REG_CPSR) >> 5 & 1
            self.yielded, t0 = False, time.thread_time()
            try: uc.emu_start(pc | thumb, 0xFFFFFFFC, timeout=self.slice_us)
            except UcError as e:
                raise PluginError(f'{self.stop or e} (pc {uc.reg_read(UC_ARM_REG_PC):#010x})') from None
            if not self.yielded and not self.stop: self.finish_strex()
            t.ctx = uc.context_save()
            if self.stop: raise PluginError(self.stop)
            spent = int((time.thread_time() - t0) * 1e9)
            self.now += min(spent // 8, 4000000) + 1000
            self.seq += 1
            t.seq = self.seq
            # a sleeper whose time has come must not starve behind busy threads
            for x in self.threads:
                if x.state == 'wait' and x.wake is not None and x.wake <= self.now:
                    self.finish(x, 0 if x.arb is None and not x.waits else TIMEOUT, 0xFFFFFFFF)

    # ---- system calls
    def on_intr(self, uc, no, _):
        if no != 2:
            self.stop = f'exception {no} at {uc.reg_read(UC_ARM_REG_PC):#010x}'
            return uc.emu_stop()
        pc = uc.reg_read(UC_ARM_REG_PC)
        thumb = uc.reg_read(UC_ARM_REG_CPSR) >> 5 & 1
        n = self.rd(pc - 2, 1)[0] if thumb else self.r32(pc - 4) & 0xFFFFFF
        a = [uc.reg_read(r) for r in R]
        f = getattr(self, f'svc_{n:02x}', None)
        if f is None:
            self.stop = f'unknown svc {n:#x} at {pc:#x}'
            return uc.emu_stop()
        h = {0x0B: 1, 0x0C: 0, 0x14: 0, 0x16: 1, 0x1D: 0, 0x20: 0, 0x2C: 1, 0x37: 1}.get(n)
        out = BAD_HANDLE if h is not None and self.get(a[h]) is None else f(a)
        if self.yielded or self.stop:
            if out is not None: self.cur.result = None; self.ret(out)
            return uc.emu_stop()
        self.ret(out)

    def ret(self, out):
        if out is None: return
        for r, v in zip(R, out if isinstance(out, tuple) else (out,)): self.uc.reg_write(r, v & 0xFFFFFFFF)

    ns = staticmethod(lambda lo, hi: (lo | hi << 32) - (1 << 64 if hi >> 31 else 0))

    def control_memory(self, op, a0, a1, size, perm):
        if op & 0xFF == 1: return 0, a0
        if op & 0xFF != 3: return 0, a0
        size = page(size)
        if op & 0x10000: a0, self.linear_next = self.linear_next, self.linear_next + size
        elif not a0: a0, self.heap_next = self.heap_next, self.heap_next + size
        if not self.region(a0): self.map(a0, size)
        return 0, a0
    def svc_01(self, a): return self.control_memory(a[0], a[1], a[2], a[3], a[4])
    def svc_a3(self, a):
        res, at = self.control_memory(a[3], a[1], 0, a[2], a[4])
        if a[0]: self.w32(a[0], at)
        return res
    def query(self, addr):
        prev = 0
        for va, size, _, _ in self.regions:
            if va <= addr < va + size:
                return 0, va, size, (5 if va == TEXT else 3), (4 if va == TEXT else 5 if va < 0x10000000 else 6), 0
            if va > addr: return 0, prev, va - prev, 0, 0, 0
            prev = va + size
        return 0xE0E01BF5
    def svc_02(self, a): return self.query(a[2])
    def svc_7d(self, a): return self.query(a[3])
    def svc_03(self, a): self.stop = 'the plugin ended the process'
    def svc_08(self, a):
        t = self.new_thread(a[0], a[1], a[2], a[3])
        self.log(f'thread {t.tid} entry {a[1]:#x} prio {a[0]:#x}')
        if t.prio < self.cur.prio: self.reschedule()
        return 0, self.handle(t)
    def reschedule(self): self.yielded = True
    def svc_09(self, a):
        self.cur.state = 'dead'; self.yielded = True
        for o in self.handles.values():
            if o.kind == 'mutex' and o.owner is self.cur: o.owner, o.depth = None, 0
    def svc_0a(self, a):
        ns = self.ns(a[0], a[1])
        self.cur.waits, self.cur.multi, self.cur.state = (), False, 'wait'
        self.cur.wake, self.yielded = self.now + max(ns, 1000), True
    def svc_0b(self, a): return 0, self.get(a[1]).prio
    def svc_0c(self, a): self.get(a[0]).prio = a[1]; self.reschedule(); return 0
    def svc_11(self, a): return 0
    def svc_13(self, a): return 0, self.handle(Obj('mutex', owner=self.cur if a[1] else None, depth=1 if a[1] else 0))
    def svc_14(self, a):
        m = self.get(a[0]); m.depth -= 1
        if m.depth <= 0: m.owner, m.depth = None, 0
        self.reschedule(); return 0
    def svc_15(self, a): return 0, self.handle(Obj('semaphore', count=a[1]))
    def svc_16(self, a): s = self.get(a[1]); old = s.count; s.count += a[2]; self.reschedule(); return 0, old
    def svc_17(self, a): return 0, self.handle(Obj('event', set=False, sticky=a[1] == 1))
    def svc_18(self, a):
        o = self.get(a[0])
        if o: o.set = True
        self.reschedule(); return 0 if o else BAD_HANDLE
    def svc_19(self, a):
        o = self.get(a[0])
        if o: o.set = False
        return 0 if o else BAD_HANDLE
    def svc_1a(self, a): return 0, self.handle(Obj('timer', set=False, sticky=a[1] == 1))
    def svc_1b(self, a): return 0
    def svc_1c(self, a): return 0
    def svc_1d(self, a): self.get(a[0]).set = False; return 0
    def svc_1e(self, a):
        r = self.region(a[1])
        return 0, self.handle(Obj('shm', size=a[2], buf=r[3] + a[1] - r[0] if r else None, va=a[1], mem=None))
    def svc_1f(self, a):
        o = self.get(a[0])
        if o is None or o.kind != 'shm': return BAD_HANDLE
        if o.va and not a[1]: return 0
        self.map(a[1], o.size, o.buf); return 0
    def svc_20(self, a): self.unmap(a[1], self.get(a[0]).size); return 0
    def svc_21(self, a): return 0, self.handle(Obj('arbiter'))
    def svc_22(self, a):
        _, addr, kind, value, lo, hi = a[:6]
        value -= (value >> 31) << 32
        if kind == 0:
            w = sorted((t for t in self.threads if t.state == 'wait' and t.arb == addr), key=lambda t: t.prio)
            for t in w if value < 0 else w[:value]: self.finish(t, 0)
            self.reschedule(); return 0
        cur = struct.unpack('<i', self.rd(addr, 4))[0]
        if cur < value:
            if kind in (2, 4): self.w32(addr, cur - 1)
            t = self.cur
            t.waits, t.multi, t.arb, t.state = (), False, addr, 'wait'
            t.wake = self.now + self.ns(lo, hi) if kind in (3, 4) and self.ns(lo, hi) >= 0 else None
            self.yielded = True; return None
        return 0
    def svc_23(self, a): return 0 if self.handles.pop(a[0], None) else BAD_HANDLE
    def svc_24(self, a):
        o = self.get(a[0])
        if o is None: return BAD_HANDLE
        self.block((o,), False, self.ns(a[2], a[3]))
    def svc_25(self, a):
        objs = [self.get(h) for h in u32s(self.rd(a[1], 4 * a[2]))]
        if None in objs: return BAD_HANDLE
        self.block(tuple(objs), bool(a[3]), self.ns(a[0], a[4]), True)
    def svc_27(self, a): return 0, self.handle(self.get(a[1]) or Obj('process'))
    def svc_28(self, a):
        t = (self.now if self.frozen is None else self.frozen) * TICKS // 10**9
        return t & 0xFFFFFFFF, t >> 32
    def svc_2a(self, a):
        kind, param = a[1], a[2]
        v = {(0x20000, 0): 1, (0x10000, 0): 0x0D000200, (0x10000, 0x201): 1, (0x10000, 0x101): 1 << 9 | 1 << 7 | 1 << 2}.get((kind, param), 0)
        return (0 if kind != 0x10001 else 0), v, 0
    def svc_2b(self, a):
        v = {0x10000: int.from_bytes(b'game\0\0\0\0', 'little'), 0x10001: self.tid64, 0x10002: 0x700000, 0x10003: 0x80000,
             0x10004: 0x80000, 0x10005: TEXT, 0x10006: TEXT + 0x700000, 0x10007: TEXT + 0x780000, 20: 0x20000000 - LINEAR}.get(a[2], 0)
        return 0, v & 0xFFFFFFFF, v >> 32
    def svc_2c(self, a): return 0, self.get(a[1]).tls, 0
    def svc_2d(self, a): return 0, self.handle(Obj('session', name=self.cstr(a[1], 16).decode()))
    def svc_33(self, a): return 0, self.handle(Obj('process'))
    def svc_35(self, a): return 0, 0x10
    svc_36 = svc_35
    def svc_37(self, a): return 0, self.get(a[1]).tid
    def svc_38(self, a): return 0, self.handle(Obj('limit'))
    def svc_39(self, a): self.wr(a[0], bytes(8 * a[3])); return 0
    svc_3a = svc_39
    def svc_3c(self, a): self.stop = f'the plugin aborted (svcBreak, lr {self.uc.reg_read(UC_ARM_REG_LR):#x})'
    def svc_3d(self, a): self.log('debug:', self.rd(a[0], a[1]).decode('utf-8', 'replace')); return 0
    def svc_52(self, a): return 0
    svc_53 = svc_54 = svc_70 = svc_7c = svc_91 = svc_92 = svc_93 = svc_94 = svc_b0 = svc_52
    def svc_80(self, a): return 0                                         # svcCustomBackdoor: no kernel, like Azahar
    def svc_90(self, a):
        r = self.region(a[0])
        return r[2] + a[0] - r[0] if r else 0
    def svc_a0(self, a):
        if a[0] == 0xFFFFFFF2: dst, src, size = a[1], a[3], a[4]
        else: dst, src, size = a[1], a[2], a[3]
        r = self.region(src)
        if not r: self.stop = f'MapProcessMemoryEx: {src:#x} is not mapped'; return
        self.map(dst, size, r[3] + src - r[0]); return 0
    def svc_a1(self, a): self.unmap(a[1], a[2]); return 0
    def svc_b3(self, a):
        op = a[1]
        if op in (5, 6) and a[2]:                                         # the menu opens; what the plugin wrote over the
            self.wr(VRAM, bytes(720 * 400)); self.wr(VRAM + 0x80000, bytes(720 * 320))  # game (missing game...) goes away
        if op == 2: self.w32(a[2], self.handle(Obj('event', set=False, sticky=False)))
        elif op == 4: self.w32(a[2], self.svc_90([a[3]]))
        elif op in (5, 6):                                                # the caller itself keeps running
            for t in self.threads: t.locked = bool(a[2]) and t.game and t is not self.cur
        return 0
    def svc_fc(self, a):                                                  # fake game: arguments of the GSP call
        d = self.game_data
        self.w32(d, self.handle(Obj('session', name='gsp::Gpu')))
        self.gsp = True
        return d, self.handle(self.gsp_event), 1, d + 0x10
    def svc_fb(self, a):                                                  # arguments of the swap function
        fb = VRAM + (0x80000 if a[0] else 0)
        self.w32(self.uc.reg_read(UC_ARM_REG_SP), 720, 1 if a[0] else 0x41, 0)
        return a[0], 0, fb, 0 if a[0] else fb
    def svc_fa(self, a):                                                  # the swap itself
        m, o = self.gspmem.mem, 0x200 + (a[0] & 1) * 0x40
        i = m[o] ^ 1
        struct.pack_into('<7I', m, o + 4 + i * 0x1C, i, a[2], a[3], 720, 1 if a[0] else 0x41, i, 0)
        m[o], m[o + 1] = i, 1
        return a[0]
    def svc_fd(self, a): self.block((self.gsp_event,), False, 33000000); self.cur.multi = False

    # ---- screens and input
    def vblank(self):
        self.frame += 1
        if self.gsp:
            m = self.gspmem.mem
            for s in (0, 1):
                o = 0x200 + s * 0x40
                if m[o + 1]:
                    i = m[o] & 1
                    self.shown[s] = struct.unpack_from('<7I', m, o + 4 + i * 0x1C)
                    m[o + 1] = 0
            cur, count = m[0], m[1]
            for ev in (2, 3):
                if count < 0x34: m[0xC + (cur + count) % 0x34] = ev; count += 1
            m[1] = count
            self.gsp_event.set = True
        h, tick = self.hid.mem, self.now * TICKS // 10**9
        for base, n, stride in ((0, 0x28, 0x10), (0xA8, 0xC8, 8)):
            i = (struct.unpack_from('<I', h, base + 0x10)[0] + 1) % 8
            if base == 0:
                old = struct.unpack_from('<I', h, 0x1C)[0]
                struct.pack_into('<4I', h, n + i * stride, self.buttons, self.buttons & ~old, old & ~self.buttons, 0)
                struct.pack_into('<I', h, 0x1C, self.buttons)
            else:
                x, y = self.touch or (0, 0)
                struct.pack_into('<HHI', h, n + i * stride, x, y, 1 if self.touch else 0)
            if i == 0: h[base + 8:base + 16] = h[base:base + 8]; struct.pack_into('<Q', h, base, tick)
            struct.pack_into('<I', h, base + 0x10, i)
        for e in getattr(self, 'hid_events', ()): e.set = True

    def frames(self, n):
        end = self.frame + n
        self.run(lambda: self.frame >= end)

    def press(self, *keys, hold=4, after=10):
        self.buttons = sum(1 << KEYS[k] for k in keys)
        self.frames(hold); self.buttons = 0; self.frames(after)

    def tap(self, x, y, hold=6, after=10):
        self.touch = (x, y); self.frames(hold); self.touch = None; self.frames(after)

    def skip(self, seconds):
        """let the frozen clocks jump, but keep the date and time that programs see"""
        self.frozen += int(seconds * 1e9)
        for k in (0x20, 0x40):
            at = 0x1FF81000 + k + 8
            self.wr(at, struct.pack('<Q', struct.unpack('<Q', self.rd(at, 8))[0] + int(seconds * TICKS)))

    def screen(self, bottom=False):
        """what the LCD shows, as a [240, width] array of RGB565"""
        fb = self.shown[int(bottom)]
        w = 320 if bottom else 400
        if not fb or not self.region(fb[1]): return np.zeros((240, w), np.uint16)
        addr, stride, fmt = fb[1], fb[3], fb[4] & 7
        raw = np.frombuffer(self.rd(addr, stride * w), np.uint8).reshape(w, stride)
        if fmt == 2: px = raw[:, :480].copy().view('<u2').astype(np.uint16)
        elif fmt < 2:
            c = raw[:, :240 * (4 - fmt)].reshape(w, 240, 4 - fmt)[:, :, -3:].astype(np.uint16)
            px = (c[..., 2] >> 3) << 11 | (c[..., 1] >> 2) << 5 | c[..., 0] >> 3
        else:
            v = raw[:, :480].copy().view('<u2').astype(np.uint16)
            if fmt == 3: px = v & 0xFFC0 | (v & 0x3E) >> 1
            else: px = (v >> 12) << 12 | (v >> 8 & 15) << 7 | (v >> 4 & 15) << 1
        return px[:, ::-1].T

    # ---- services
    def svc_32(self, a):
        s = self.get(a[0])
        if s is None: return BAD_HANDLE
        cb = self.cur.tls + 0x80
        c = u32s(self.rd(cb, 0x100))
        cmd = c[0] >> 16
        name = s.kind if s.kind != 'session' else s.name
        fn = getattr(self, 'ipc_' + ''.join(ch if ch.isalnum() else '_' for ch in name.split(':')[0]), None)
        out = fn(s, cmd, c) if fn else None
        if out is None:
            if (name, cmd) not in self.unknown:
                self.unknown.add((name, cmd)); self.log(f'{name}: command {c[0]:#010x} ignored')
            out = (0,)
        self.w32(cb, cmd << 16 | len(out) << 6, *out)
        return 0

    def ipc_srv(self, s, cmd, c):
        if cmd == 5:
            name = struct.pack('<2I', c[1], c[2])[:c[3]].decode()
            return 0, 0x10, self.handle(Obj('session', name=name))
        if cmd == 2: return 0, 0, self.handle(Obj('semaphore', count=0))
        return (0,)
    def ipc_plg(self, s, cmd, c):
        if cmd == 2: return 0, 1
        if cmd == 8: return 0, 0x01000300
        if cmd == 9: return (0xE0E01BF4,)
        if cmd == 10:
            self.wr(c[2], (self.plugin_path.encode() + b'\0')[:255]); return (0,)
        if cmd == 7: self.log('error message:', self.cstr(c[3]).decode('utf-8', 'replace'), self.cstr(c[5]).decode('utf-8', 'replace')); return (0,)
    def ipc_gsp__Gpu(self, s, cmd, c): return self.ipc_gsp(s, cmd, c)
    def ipc_gsp(self, s, cmd, c):
        if cmd == 0x13: self.gsp = True; return 0, 0, 0, self.handle(self.gspmem)
        return (0,)
    def ipc_APT(self, s, cmd, c):
        if cmd == 1: return 0, 0, 0, 0, 0, self.handle(Obj('mutex', owner=None, depth=0))
        if cmd == 0x44: return 0, FONT_VA, 0, self.handle(self.font_shm)
        return (0,)
    def ipc_cfg(self, s, cmd, c):
        if cmd == 1:
            size, blk = c[1], c[2]
            v = {0xA0002: b'\0', 0xA0000: 'Preview'.encode('utf-16le')}.get(blk, b'')
            self.wr(c[4], v[:size].ljust(size, b'\0')); return (0,)
        if cmd == 2: return 0, 0                                          # region: Japan
        if cmd == 5: return 0, 4
        return (0,)
    def ipc_hid(self, s, cmd, c):
        if cmd == 10:
            self.hid_events = [Obj('event', set=False, sticky=False) for _ in range(5)]
            return (0, 0x14000000, self.handle(self.hid), *map(self.handle, self.hid_events))
        return (0,)
    def ipc_ir(self, s, cmd, c):
        if cmd == 1: return 0, 0, self.handle(Obj('event', set=False, sticky=False)), self.handle(self.irmem)
        return (0,)
    def ipc_mcu(self, s, cmd, c): return (0, 100) if cmd == 5 else (0, 0)
    def ipc_ptm(self, s, cmd, c): return (0, 5) if cmd == 7 else (0, 0)
    def ipc_ac(self, s, cmd, c): return 0, 0
    def ipc_csnd(self, s, cmd, c):
        if cmd == 1:
            self.csnd = self.shared(max(c[1], 0x1000))
            return 0, 0, self.handle(Obj('mutex', owner=None, depth=0)), self.handle(self.csnd)
        if cmd == 3:                                                      # commands done (nothing is played)
            if c[1] + 4 < self.csnd.size: self.csnd.mem[c[1] + 4] = 1
            return (0,)
        if cmd == 5: return 0, 0xFFFFFF00
        return (0,)

    def path(self, kind, size, ptr):
        raw = self.rd(ptr, size) if size else b''
        p = raw.decode('utf-16le') if kind == 4 else raw.decode('utf-8', 'replace')
        parts = [x for x in p.split('\0')[0].replace('\\', '/').split('/') if x not in ('', '.')]
        if '..' in parts: return None
        return os.path.join(self.sd, *parts)
    def ipc_fs(self, s, cmd, c):
        if cmd == 0x80C: return 0, 1, 0
        if cmd in (0x802, 0x803):
            if cmd == 0x802: kind, size, mode, ptr = c[4], c[5], c[6], c[9]
            else: kind, size, mode, ptr = c[5], c[6], c[7], c[12]
            p = self.path(kind, size, ptr)
            if p is None or cmd == 0x803 and c[2] != 9: return (FS_NOT_FOUND,)
            if os.path.isdir(p) or not os.path.exists(p) and not mode & 4: return (FS_NOT_FOUND,)
            if not os.path.exists(p):
                if not os.path.isdir(os.path.dirname(p)): return (FS_NOT_FOUND,)
                open(p, 'wb').close()
            return 0, 0x10, self.handle(Obj('file', f=open(p, 'r+b')))
        if cmd in (0x804, 0x806, 0x807, 0x80B, 0x808, 0x809):
            if cmd == 0x80B: p = self.path(c[3], c[4], c[6])
            elif cmd == 0x808: p = self.path(c[4], c[5], c[10])
            elif cmd == 0x809: p = self.path(c[4], c[5], c[8])
            else: p = self.path(c[4], c[5], c[7])
            if p is None: return (FS_NOT_FOUND,)
            if cmd == 0x80B:
                if not os.path.isdir(p): return (FS_NOT_FOUND,)
                return 0, 0x10, self.handle(Obj('dir', items=sorted(os.scandir(p), key=lambda e: e.name)))
            if cmd in (0x808, 0x809):
                if os.path.exists(p): return (FS_EXISTS,)
                if not os.path.isdir(os.path.dirname(p)): return (FS_NOT_FOUND,)
                if cmd == 0x809: os.mkdir(p)
                else:
                    with open(p, 'wb') as f: f.truncate(c[7])
                return (0,)
            if not os.path.exists(p): return (FS_NOT_FOUND,)
            if cmd == 0x804: os.remove(p)
            elif cmd == 0x807: shutil.rmtree(p)
            else: os.rmdir(p)
            return (0,)
        if cmd in (0x805, 0x80A):
            a, b = self.path(c[4], c[5], c[11]), self.path(c[8], c[9], c[13])
            if not a or not b or not os.path.exists(a): return (FS_NOT_FOUND,)
            os.rename(a, b); return (0,)
        if cmd == 0x814: return 0, 512, 32768, 0x100000, 0x80000
        if cmd in (0x812, 0x817): return 0, 1, 0
        return (0,)
    def ipc_file(self, s, cmd, c):
        f = s.f
        if cmd == 0x802:
            f.seek(c[1] | c[2] << 32); b = f.read(c[3]); self.wr(c[5], b); return 0, len(b)
        if cmd == 0x803:
            f.seek(c[1] | c[2] << 32); f.write(self.rd(c[6], c[3])); f.flush(); return 0, c[3]
        if cmd == 0x804: f.seek(0, 2); n = f.tell(); return 0, n & 0xFFFFFFFF, n >> 32
        if cmd == 0x805: f.truncate(c[1] | c[2] << 32); return (0,)
        if cmd == 0x808: f.close(); return (0,)
        if cmd == 0x80C: return 0, 0, self.handle(s)
        return (0,)
    def ipc_dir(self, s, cmd, c):
        if cmd != 0x801: return (0,)
        items, s.items = s.items[:c[1]], s.items[c[1]:]
        for i, e in enumerate(items):
            b = bytearray(0x228)
            n = e.name.encode('utf-16le')[:0x208]; b[:len(n)] = n
            b[0x21C] = e.is_dir(); struct.pack_into('<Q', b, 0x220, e.stat().st_size)
            self.wr(c[3] + i * 0x228, b)
        return 0, len(items)
