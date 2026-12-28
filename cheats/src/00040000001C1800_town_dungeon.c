/* Snack World: town dungeon (same steps as Snackworld.3gx v1.0.153) + the fix:
   the game never gives out a character or body number that a unit of the battle still has (keep_chara, keep_body).
   Top screen color = bits of n: 2 green = it kept the player's character, 1 red = it kept the player's body,
   7 white = an enemy still has the player's character, 3 yellow = an enemy still has its body, 5 purple = an ally has one
   START in town starts it. All hooks do nothing extra while it is not running.
   build: tools/re/ar.py asm NAME THIS 63FBBC=field:bl 64026C=leave:bl 64096C=enter:bl 4E1BE8=battle:bl 4980E8=notable
     64B704=noevent:bl 64BBC0=noevent:bl 54CE18=noevent:bl 54CCC8=notitle:bl 54CDD0=nowait
     65D270=cguard 686214=bguard key:8=8B8520:1 */
typedef unsigned u32; typedef unsigned short u16; typedef unsigned char u8;
#define W(a) (*(u32 *)(a))
#define H(a) (*(u16 *)(a))
#define B(a) (*(u8 *)(a))
#define F(a) (*(float *)(a))
#define C0(f) ((u32 (*)(void))(f))()
#define C1(f, a) ((u32 (*)(u32))(f))((u32)(a))
#define C2(f, a, b) ((u32 (*)(u32, u32))(f))((u32)(a), (u32)(b))
#define C3(f, a, b, c) ((u32 (*)(u32, u32, u32))(f))((u32)(a), (u32)(b), (u32)(c))
struct State { u32 ask, on, leaving, clear, clock, seen, queue, timer; };
#define S ((struct State *)0x8B8520)
#define FILL 0x90202204
#define NAME 0x7357A000
#define ARM __attribute__((target("arm"), noinline, section(".text2")))   /* the rest is Thumb: smaller. Float needs ARM */

asm(".text\n.arm\n"
"notable: push {r0,r1}\n ldr r0,=0x8B8524\n ldr r0,[r0]\n teq r0,#0\n pop {r0,r1}\n bne 1f\n cmp r0,#0\n ldreq pc,=0x498888\n1: ldr pc,=0x4980EC\n"
"noevent: ldr r12,=0x8B8524\n ldr r12,[r12]\n cmp r12,#0\n ldreq pc,=0x46D118\n mov r0,#0\n bx lr\n"
"notitle: ldr r12,=0x8B8524\n ldr r12,[r12]\n cmp r12,#0\n ldreq pc,=0x4E4D74\n bx lr\n"
"nowait: ldr r1,=0x8B8524\n ldr r1,[r1]\n cmp r1,#0\n bne 1f\n cmp r0,#0\n ldrne pc,=0x54CF14\n1: ldr pc,=0x54CDD4\n"
"battle: push {r0-r2,lr}\n vpush {d0-d7}\n bl battle_step\n vpop {d0-d7}\n pop {r0-r2,lr}\n ldr pc,=0x61A198\n"
"cguard: ldr r0,[r0,#4]\n push {r0-r3,r12,lr}\n mov r2,r12\n bl keep_chara\n cmp r0,#0\n pop {r0-r3,r12,lr}\n movne r0,#1\n ldr pc,=0x65D274\n"
"bguard: push {r0-r3,r12,lr}\n bl keep_body\n pop {r0-r3,r12,lr}\n ldr r2,[r0]\n ldr pc,=0x686218\n"
"field: ldr pc,=town\nleave: ldr pc,=left\nenter: ldr pc,=begin\n"
".ltorg\n.globl field,leave,enter,notable,noevent,notitle,nowait,battle,cguard,bguard\n");

static u32 obj(u32 slot) { u32 p = W(slot); return p ? W(p + 0x10) : 0; }
__attribute__((section(".text2"), noinline)) static u32 me(void) {
    u32 p = W(0x804CA8), m = p ? W(p) : 0;
    if (!S->on || !m || B(m + 0x150) || (B(m + 0x28) & 0x40)) return 0;
    return C1(0x4CA258, m);
}
static void hit(u32 n) {                 /* each one once, in order */
    if (S->seen & 1u << n) return;
    S->seen |= 1u << n;
    u32 q = S->queue, s = 0;
    while (q >> s) s += 4;
    S->queue = q | n << s;
}
static void show(void) {
    u32 t = S->timer, q = S->queue;
    if (!t && q) t = 75;
    if (!t) return;
    S->timer = --t;
    u32 n = q & 15;
    *(volatile u32 *)FILL = t < 12 ? 0 : 0x1000000 | ((n & 1) | (n & 2) << 7 | (n & 4) << 14) * 0xFF;
    if (!t) S->queue = q >> 4;
}
/* the fix. A free record has 0 in +0x28 and +0x30 */
#define RECORDS(p) (p = me(), p ? W(W(0x804CA8)) + 0x18160 : 0)
__attribute__((used)) u32 keep_chara(u32 name, u32 i, u32 empty) {   /* 1 = say "used" though the name is empty */
    u32 p, o;
    if ((!name || name == empty) && (o = RECORDS(p)))
        for (u32 n = 42; n--; o += 0xA70)
            if (W(o + 0x28) == (0x10000 | i)) {
                if (o == p) hit(2);
                return 1;
            }
    return 0;
}
__attribute__((used)) void keep_body(u32 pool) {
    u32 p, o = RECORDS(p);
    if (o && W(pool))
        for (u32 n = 42, t = W(pool + 4); n--; o += 0xA70) {
            u32 b = W(o + 0x30), i = b & 0xFFFF, a = W(t + 4) + (i >> 3), m = 1 << (i & 7);
            if (!b || i >= W(t + 8) || B(a) & m) continue;
            B(a) |= m;
            W(t + 0xC)++;
            if (o == p) hit(1);
        }
}

/* not a story quest: the highest level cleared one, or else the lowest level one */
static u32 quest_row(u32 flags, u32 quests) {
    u32 row = W(quests + 0x10), n = H(quests + 0x1E), best = 0;
    int top = -100000;
    for (; row && n; n--, row += 0x70) {
        u32 num = (u32)W(row + 8) << 10 >> 10, i = (u32)W(row + 0xC) << 4 >> 24;
        for (u32 d = 100 << 16; d >= 100; d >>= 1) if (num >= d) num -= d;    /* % 100 */
        if (!W(row) || !num || !i || !W(row + 0x24)) continue;
        int lv = (u32)W(row + 0x10) << 22 >> 22;
        if (!(B(flags + 0x1290 + (i >> 3)) >> (i & 7) & 1)) lv = ~lv;
        if (lv > top) top = lv, best = row;
    }
    return best;
}
u32 town(u32 a) {
    struct State *s = S;
    if (s->on) s->on = 0;
    show();
    u32 ask = s->ask;
    s->ask = 0;
    if (!ask) return C1(0x3F8EAC, a);
    u32 map = W(0x804CB8), move = W(0x804CB0), quest = obj(0x804D30), quests = obj(0x804FD8),
        bt = W(0x804CA8), ph = W(a + 8);
    if (!map || !move || !quest || !quests || !bt || W(bt) || !ph || (W(move) && W(move) != 3) || C1(0x473290, map) ||
        C0(0x3F39A8) || (W(W(0x804C7C) + 0x4E2C) >> 17 & 0xFF) || C1(0x3F04D0, 0x852EB369))
        return C1(0x3F8EAC, a);
    u32 id = C1(0x4601D8, 0), m = C2(0x6F5118, map, &id), here = C2(0x65CEF4, map, map + 0x390BC), row = quest_row(obj(0x804CF0), quests);
    if (!m || !here || !row) return C1(0x3F8EAC, a);
    C2(0x122328, quest, W(row));
    C1(0x4623F8, row);
    C3(0x3F0620, 0xD477188D, 1, 1);
    C3(0x1306A0, 0x207F66E1, 3, 1);
    C3(0x1306A0, 0x0BCB1ECB, 3, 1);
    for (u32 i = 0; i < 12; i += 4) W(here + 0x15C + i) = W(m + 0x1C + i);
    B(ph + 9) = 0xC;
    s->seen = s->queue = s->timer = s->clock = 0;
    s->on = s->clear = s->leaving = 1;
    return 0;          /* nothing more this frame */
}
u32 left(void) { u32 l = S->leaving; S->leaving = 0; return l; }
u32 begin(u32 app, u32 scene) {
    if (S->clear) {
        S->clear = 0;
        if (W(0x804CC0)) C2(0x54580C, W(0x804CC0), 1);
        C1(0x479D38, 0);
        if (W(0x804CB8)) C1(0x66144C, W(0x804CB8));
    }
    return C2(0x6BB5F0, app, scene);
}

struct Line { u32 shape, group; float a[3], b[3]; u32 zero; };
struct Hit { u8 pad[0x38], skip, pad2[3]; float at; };
__attribute__((section(".text2"), noinline)) static u32 cast(struct Line *l, struct Hit *h) {
    u32 n = 0;
    ((void (*)(u32, struct Line *, struct Hit *, u32, u32 *))0x6F77D8)(W(0x804CB8) + 0x371A8, l, h, 16, &n);
    return n < 16 ? n : 16;
}
/* fixed list, the same as Snackworld.3gx: the quest's own table can be empty */
asm(".text\n.p2align 2\nmonsters: .word 0x2E4B10B2,0x32EDEEE4,0x97351DE0,0x9C695ADD,0x24D53DB8,0x35E44638,0x2517578F,0x37A2F861\n");
extern const u32 monsters[8];
/* a floor 150-400 away, at about the same height */
ARM static u32 place(const float *me, float *out, int rx, int rz) {
    struct Hit h[16];
    struct Line l;
    float dx = rx, dz = rz, d = dx * dx + dz * dz, best = 80.f;
    if (d < 22500.f || d > 160000.f) return 0;
    l.shape = 2; l.group = 1; l.zero = 0;
    l.a[1] = 10000.f; l.b[1] = -10000.f;
    l.a[0] = l.b[0] = out[0] = me[0] + dx; l.a[2] = l.b[2] = out[2] = me[2] + dz;
    for (u32 n = cast(&l, h); n;) {
        float v = 10000.f - 20000.f * h[--n].at, g = __builtin_fabsf(v - me[1]);
        if (!h[n].skip && g < best) best = g, out[1] = v;
    }
    return best < 80.f;
}
static void add(u32 sp, u32 p) {
    u32 empty = 0, alive = 0, i = 72, q = sp + 0x18 + 71 * 0x58, id, slot = 0;
    for (; i--; q -= 0x58) {
        if (!W(q)) empty = q, slot = i;
        else if (W(q) == NAME + i) alive++;
    }
    if (++S->clock < 40 || alive >= 6 || !(q = empty) || !W(0x804CB8)) return;
    if (!C1(0x3DCE6C, id = monsters[C1(0x1190A4, 8)])) return;
    float at[3];
    if (!place((float *)(p + 0x34), at, C1(0x1190A4, 801) - 400, C1(0x1190A4, 801) - 400)) return;
    S->clock = 0;
    u32 keep = B(q + 0xA) & 0xC8;
    for (i = 4; i < 0x58; i += 4) if (i <= 0x1C || i == 0x28 || i == 0x44) W(q + i) = i == 8 ? W(q + 8) & 0xFF000000 : i == 0x10 ? W(q + 0x10) >> 16 << 16 : 0;
    B(q + 0xA) = keep;
    B(q + 9) = 2;
    W(q + 0x2C) = 0xFFFFFFFF;
    W(q + 0x30) = id;
    W(q + 0x34) = 0x40;
    for (i = 0; i < 3; i++) W(q + 0x38 + i * 4) = ((u32 *)at)[i];
    B(q + 8) = 3;
    W(q) = NAME + slot;     /* the game finds a slot by its name: keep them different */
}
__attribute__((used)) void battle_step(u32 sp) {
    u32 mgr = sp - 0x8CB90, p;
    S->ask = 0;
    show();
    if (!(p = me())) return;
    if (B(sp + 0x2258)) add(sp, p);
    for (u32 i = 0, o = mgr + 0x18160; i < 42; i++, o += 0xA70)
        if (o != p && H(o) != 0xFFFF)
            for (u32 k = 0x28; k <= 0x30; k += 8)
                if (W(p + k) && W(o + k) == W(p + k)) hit(!(W(o + 4) & 0xF0) ? 5 : k == 0x28 ? 7 : 3);
}
