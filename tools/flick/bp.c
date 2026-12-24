/* Breakpoints that replace one instruction only (included by flick.c).
 *
 * The original wrote two words (ldr pc, [pc, #-4] / stub) over the game's code, so neither the
 * instruction at the address nor the next one could be a branch or PC-relative, and a jump to the
 * second word crashed. Now the address gets "b veneer"; the veneer (8 bytes per breakpoint, in the
 * unused end of the last page of the game's code) jumps to the stub in the plugin, which also
 * replaces most branches and PC-relative instructions by equal ones. The original way remains for
 * code that is too far away or a game without such space.
 */
extern int  write32(u32 addr, u32 value, u32 old), movable(u32 ins, int may_write_pc);
extern void clear_icache(void), get_process_info(long long *out, u32 process, u32 type);
extern void bp_hit(void *b, u32 *regs, u32 *cpsr);
extern u8   bp_used[], bp_stubs[];
enum { B_CODE2 = 8, B_STUB = 0xc, B_REMOVED = 0x11, BP_COUNT = 32, BP_SIZE = 0x150 };
enum { LDR_PC_NEXT = 0xe51ff004 };                                  /* ldr pc, [pc, #-4] */
#define MEM(a) (*(volatile u32 *)(a))

/* instructions for the stub: s[5], s[6] and the word s[11] that they can load */
static int bp_move(u32 ins, u32 at, u32 *s) {
    u32 cond = ins & 0xf0000000, rd = ins >> 12 & 15, imm = ins & 0xfff, load = cond | 0x059f0000;
    s[5] = ins; s[6] = 0xe320f000; s[11] = 0;                       /* nop */
    if (cond == 0xf0000000) return 0;
    if ((ins & 0x0e000000) == 0x0a000000) {                         /* b, bl */
        s[11] = at + 8 + ((int)(ins << 8) >> 6);
        s[5] = load | 0xf010;
        if (ins & 0x01000000) { s[5] = load | 0xe004; s[6] = load | 0xf00c; }   /* lr = s[8] first */
        return 1;
    }
    if ((ins & 0x0ffffff0) == 0x012fff30 && (ins & 15) < 14) {      /* blx register */
        s[5] = load | 0xe004; s[6] = ins & ~0x20u;
        return 1;
    }
    if ((ins & 0x0f7f0000) == 0x051f0000 && rd != 15) {             /* ldr rd, [pc, #x] */
        s[11] = at + 8 + (ins & 0x00800000 ? imm : -imm);
        s[5] = load | rd << 12 | 16; s[6] = cond | 0x05900000 | rd << 16 | rd << 12;
        return 1;
    }
    if (((ins & 0x0fff0000) == 0x028f0000 || (ins & 0x0fff0000) == 0x024f0000) && rd != 15) {   /* adr */
        u32 r = imm >> 7 & 30, v = imm & 255;
        if (r) v = v >> r | v << (32 - r);
        s[11] = at + 8 + (ins & 0x00800000 ? v : -v);
        s[5] = load | rd << 12 | 16;
        return 1;
    }
    if ((ins & 0x0f3f0f00) == 0x0d1f0a00) {                         /* vldr s, [pc, #x]: a copy of the constant */
        imm = (ins & 255) * 4; at += 8 + (ins & 0x00800000 ? imm : -imm);
        if (!readable(at, 1)) return 0;
        s[11] = MEM(at);
        s[5] = (ins & 0xff40ff00) | 0x009f0004;
        return 1;
    }
    if ((ins & 0x0ffffff0) == 0x012fff10 && (ins & 15) != 15) return 1;                     /* bx register */
    if ((ins & 0x0e000010) == 0x06000010 && rd != 15 && (ins & 15) != 15) return 1;         /* sxth, uxtb, ... */
    return movable(ins, 1);
}

/* unused end of the game's code: the zeros before the end of its last page */
static u32 veneer_from, veneer_end;
static void veneer_find(void) {
    long long start = 0, size = 0;
    if (veneer_end) return;
    get_process_info(&size, 0xffff8001, 0x10002); get_process_info(&start, 0xffff8001, 0x10005);
    u32 end = ((u32)start + (u32)size + 0xfff) & ~0xfffu, a = end;
    if (!size || !readable(end - 4, 1)) { veneer_from = veneer_end = 8; return; }
    while (a > end - 0x1000 && !MEM(a - 4)) a -= 4;
    a = (a + 16 + 7) & ~7u;                                         /* the code may end with some zeros */
    veneer_from = a < end ? a : end; veneer_end = end;
}
static u32 veneer(int i, u32 at) {
    veneer_find();
    u32 v = veneer_end - 8 * (i + 1), stub = (u32)bp_stubs + i * 0x30;
    if (veneer_end - veneer_from < 8u * (i + 1) || v - at + 0x1f00000 > 0x3e00000) return 0;
    if (!MEM(v) && !MEM(v + 4)) return v;
    return MEM(v) == LDR_PC_NEXT && MEM(v + 4) == stub ? v : 0;     /* somebody else's code */
}

/* bytes replaced by a breakpoint that is on */
static u32 bp_bytes(const u8 *b) { return MEM(BP(b, B_STUB) + 32) - BP(b, B_ADDR); }
static u8 *bp_at(u32 a) {
    for (int i = 0; i < BP_COUNT; i++) {
        u8 *b = bp_table + i * BP_SIZE;
        if (bp_used[i] && b[B_ON] && a - BP(b, B_ADDR) < bp_bytes(b)) return b;
    }
    return 0;
}

/* may a new breakpoint be put at this address? */
__attribute__((used)) static int bp_ok(u32 ins, u32 at) {
    u32 s[12]; int i = 0;
    if (bp_at(at)) return 0;
    while (i < BP_COUNT - 1 && bp_used[i]) i++;
    if (bp_move(ins, at, s) && veneer(i, at)) return 1;
    return movable(ins, 0) && movable(MEM(at + 4), 1) && !bp_at(at + 4);
}
__attribute__((naked)) void hook_bp_ok(void) { __asm__("mov r1, r7\n b bp_ok"); }

/* stub -> here: r0 = breakpoint, sp = r0-r12, lr. Also keeps the VFP registers, which the original did not */
__attribute__((naked, used)) static void bp_enter(void) {
    __asm__("mov r1, sp\n mrs r2, cpsr\n vmrs r3, fpscr\n push {r2, r3, r12, lr}\n mov r2, sp\n"
            "vpush {d0-d7}\n mov r4, sp\n mov r3, #0x03000000\n vmsr fpscr, r3\n bic sp, sp, #7\n bl bp_hit\n"
            "mov sp, r4\n vpop {d0-d7}\n pop {r2, r3, r12, lr}\n vmsr fpscr, r3\n msr cpsr_f, r2\n bx lr");
}

int hook_bp_on(u8 *b) {
    u32 at = BP(b, B_ADDR), stub = BP(b, B_STUB), v;
    if (b[B_ON]) return 1;
    u32 s[12] = { 0xe92d5fff, 0xe59f0018, 0xe1a0e00f, 0xe59ff014, 0xe8bd5fff, 0, 0,     /* push, r0 = s[9], call s[10], pop */
                  LDR_PC_NEXT, at + 4, (u32)b, (u32)bp_enter, 0 };
    v = bp_move(BP(b, B_CODE), at, s) ? veneer((b - bp_table) / BP_SIZE, at) : 0;
    if (!v) {
        if (!movable(BP(b, B_CODE), 0) || !movable(BP(b, B_CODE2), 1)) return 0;
        s[5] = BP(b, B_CODE); s[6] = BP(b, B_CODE2); s[8] = at + 8;
    }
    for (int i = 0; i < 12; i++) if (!write32(stub + i * 4, s[i], 0)) return 0;
    u32 to = v ? v : at;
    if (!write32(to + 4, stub, 0)) return 0;
    if (!write32(to, LDR_PC_NEXT, 0)) { if (!v) write32(at + 4, BP(b, B_CODE2), 0); clear_icache(); return 0; }
    clear_icache();
    if (v) {
        if (!write32(at, 0xea000000 | ((v - at - 8) >> 2 & 0xffffff), 0)) return 0;
        clear_icache();
    }
    b[B_ON] = 1;
    return 1;
}
void hook_bp_off(u8 *b) {
    if (!b[B_ON]) return;
    write32(BP(b, B_ADDR), BP(b, B_CODE), 0);
    if (bp_bytes(b) == 8) write32(BP(b, B_ADDR) + 4, BP(b, B_CODE2), 0);
    clear_icache();
    b[B_ON] = 0;
}
/* original instruction under a breakpoint; and removal after an exception there */
int hook_bp_original(u32 a, u32 *ins) {
    u8 *b = bp_at(a);
    if (!b) return 0;
    *ins = MEM(b + B_CODE + (a - BP(b, B_ADDR) & 4));
    return 1;
}
int hook_bp_remove(u32 a, u32 *at) {
    u8 *b = bp_at(a & ~3u);
    if (!b) return 0;
    write32(BP(b, B_STUB) + 0x2c, BP(b, B_ADDR), 0);
    write32(BP(b, B_STUB) + 0x14, 0xe59ff010, 0);                   /* threads in the stub: back to the address */
    hook_bp_off(b);
    b[B_REMOVED] = 1;
    *at = BP(b, B_ADDR);
    return 1;
}
