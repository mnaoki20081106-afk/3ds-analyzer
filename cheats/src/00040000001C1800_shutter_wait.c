/* Snack World: a photo chance after every defeated enemy, all done after the defeat (nothing at the enemy's appearance).
   The game reads the photo's model when the enemy appears. An enemy without a key gets it here, so the model is still
   being read (+0x36 = 0) when 0x42CD74 makes the photo object: it was empty. create() waits until the model is there.
   Top screen: 1 red = the model was not there yet (the cause), 2 green = made after the wait, 3 yellow = gave up,
   7 white = the script did not say "start" by itself
   build: tools/re/ar.py asm NAME THIS 42C580=defeat:bl 42CD74=create:bl 4CB118=tick:bl 4CB164=mark:bl */
typedef unsigned u32; typedef unsigned short u16; typedef unsigned char u8;
#define W(a) (*(u32 *)(a))
#define H(a) (*(u16 *)(a))
#define B(a) (*(u8 *)(a))
#define C1(f, a) ((u32 (*)(u32))(f))((u32)(a))
#define C2(f, a, b) ((u32 (*)(u32, u32))(f))((u32)(a), (u32)(b))
#define C3(f, a, b, c) ((u32 (*)(u32, u32, u32))(f))((u32)(a), (u32)(b), (u32)(c))
#define EVENT(b, id, args, n) ((void (*)(u32, u32, u32, u32 **, u32))0x4E4D74)(b, 0, id, args, n)
struct Wait { u32 battle, frames, v[9][2]; };
struct State { u32 queue, timer, mark[4][2]; struct Wait w[3]; };
#define S ((struct State *)0x8B8EE0)   /* 0x118 bytes at the end of the .bss page, zero at the start */
#define FILL 0x90202204
#define TWO __attribute__((section(".text2"), noinline))

asm(".text\n.arm\n"
"defeat: push {r1-r3,r12,lr}\n sub sp,sp,#4\n mov r0,r4\n mov r1,r5\n bl on_defeat\n add sp,sp,#4\n pop {r1-r3,r12,lr}\n ldrh r0,[r4]\n bx lr\n"
"tick: push {r1-r3,r12,lr}\n sub sp,sp,#4\n mov r0,r4\n bl on_tick\n add sp,sp,#4\n pop {r1-r3,r12,lr}\n add r0,r4,#0x96000\n bx lr\n"
"mark: bxeq lr\n push {r1-r3,r12,lr}\n sub sp,sp,#4\n mov r0,r5\n mov r1,r4\n bl on_mark\n add sp,sp,#4\n pop {r1-r3,r12,lr}\n cmp sp,#0\n bx lr\n"
"create: ldr pc,=on_create\n"
".ltorg\n.globl defeat,tick,mark,create\n");

static void hit(u32 n) { u32 s = 0; while (S->queue >> s) s += 4; if (s < 32) S->queue |= n << s; }
TWO static u32 slot(u32 bt, u32 key) {
    for (u32 i = 0, s = bt + 0x98F88; i < 8; i++, s += 0x24) if (key && W(s) == key) return s;
    return 0;
}
TWO static u32 owner(u32 bt, u32 dead, u32 kind) {   /* a living enemy that has a key */
    for (u32 i = 0, r = bt + 0x18160, s, c; i < 42; i++, r += 0xA70)
        if (r != dead && H(r) == i && (s = slot(bt, W(r + 0x63C))) && (!kind || W(s + 0x14) == kind) &&
            (c = C2(0x58BDA8, bt + 0x35050, r + 8)) && (int)W(c + 0x196C) > 0) return r;
    return 0;
}
TWO __attribute__((used)) void on_defeat(u32 r, u32 c) {
    u32 p = W(0x804CA8), bt = p ? W(p) : 0, f = W(r + 4), key = 0, o;
    if (!bt || W(r + 0x63C) || (int)W(c + 0x196C) > 0 || f & 0x1000000 || !(f & W(0x6DDDD0) & 0xFF) || !C1(0x4EB360, H(r))) return;
    if ((o = owner(bt, r, W(c + 0x28)))) { key = W(o + 0x63C); W(o + 0x63C) = 0; W(r + 0x63C) = key; return; }
    char n[32];
    for (u32 id = H(r + 2); !key || slot(bt, key); id += 0x10000) {     /* the same kind of key as the game's */
        C3(0x100101, n, 0x4339F4, id);
        key = C1(0x13574C, n);
    }
    if (!C3(0x5D4804, bt + 0x98F68, key, W(c + 0x28))) {        /* full: take one of another kind, and read this one's model */
        if (!(o = owner(bt, r, 0))) return;
        key = W(o + 0x63C); W(o + 0x63C) = 0;
    }
    W(r + 0x63C) = key;
    u32 v[4] = {2, key, 2, B(r + 0x681) & 0x20 ? 0x71842605 : W(c + 0x20)}, *a[2] = {v, v + 2};
    EVENT(bt, 0x7BDCD904, a, 2);
}
/* 0 = no such file was asked for, 1 = being read, 2 = there */
__attribute__((noinline)) static u32 state(u32 look) {
    char n[80];
    u32 r = 2, o;
    if (!C2(0x1414FC, n, look)) return 0;
    if (!(o = C2(0x6FB568, W(0x804C7C), n))) return 0;
    if (!B(o + 0x36)) r = 1;
    C3(0x100101, n + 32, 0x5CCCFC, n);      /* "%s_mot" */
    o = C2(0x6FB568, W(0x804C7C), n + 32);
    if (o && !B(o + 0x36)) r = 1;
    return r;
}
__attribute__((used)) void on_create(u32 bt, u32 z, u32 id, u32 **a, u32 n) {
    if (state(a[1][1]) != 2)
        for (struct Wait *w = S->w; w < S->w + 3; w++)
            if (!w->battle || w->battle != bt) {
                for (u32 i = 0; i < 9; i++) w->v[i][0] = a[i][0], w->v[i][1] = a[i][1];
                w->battle = bt; w->frames = 0;
                hit(1);
                return;
            }
    EVENT(bt, id, a, n);
}
__attribute__((used)) void on_tick(u32 bt) {
    struct State *s = S;
    if (!s->timer && s->queue) s->timer = 60;
    if (s->timer) {
        u32 t = --s->timer, n = s->queue & 15;
        *(volatile u32 *)FILL = t < 10 ? 0 : 0x1000000 | ((n & 1) | (n & 2) << 7 | (n & 4) << 14) * 0xFF;
        if (!t) s->queue >>= 4;
    }
    for (struct Wait *w = s->w; w < s->w + 3; w++) {
        if (!w->battle) continue;
        u32 r = state(w->v[1][1]), t = ++w->frames, *a[9];
        if (w->battle == bt && slot(bt, w->v[0][1])) {
            if (r == 1 ? t < 300 : !r && t < 60) continue;
            if (r != 1) {
                for (u32 i = 0; i < 9; i++) a[i] = w->v[i];
                EVENT(bt, 0xAC212687, a, 9);
            }
            hit(r == 1 ? 3 : 2);
        }
        w->battle = 0;
    }
}
/* the script starts it by itself. Only if it does not for a while, do it here */
__attribute__((used)) u32 on_mark(u32 c, u32 bt) {
    u32 f = B(c + 0x19), key = W(c);
    if (f & 1 || !slot(bt, key)) return f;
    u32 (*m)[2] = S->mark, i = 0;
    while (i < 3 && m[i][0] != key && slot(bt, m[i][0])) i++;
    if (m[i][0] != key) m[i][0] = key, m[i][1] = 0;
    if (m[i][1] < 120) { m[i][1]++; return f; }
    u32 *p = (u32 *)C1(0x6FECD4, W(c + 4));
    if (!(p[0] | p[1] | p[2]) || C1(0x6E08F4, bt)) return f;
    if (m[i][1] == 120) m[i][1]++, hit(7);
    return f | 1;
}
