/* One-screen settings of a watchpoint or breakpoint (included by flick.c).
 *
 * The lists of the original menus (wp_menu, bp_menu) stay. Choosing an address in them opens the
 * screens below instead of the original second list (hook_*_detail). What is not a switch or a
 * button here is still done by the original menus: they run once more with the first answers
 * given in advance (run_menu), so that only the wanted part shows.
 */
#include "small_font.h"

extern u32  buttons_down;
extern void scan_input(void), touch_pos(int *xy), pause_game(int), resume_game(int);
extern int  closing(void), pauses, menu_keeps_top(int), menu_open(void);
extern void use_screen(int top), end_frame(int), restore_screens(void), restore_screen(void *, int);
extern void *bottom_screen;
extern void number_make(void *box, const Str *title), number_free(void *box);
extern int  number_ask(void *box, u32 *value, u32 start), list_choose(void *);
extern int  readable(u32 addr, int);
extern void hex_editor(u32 addr, int);
extern void wp_set(int slot, u32 addr, int size, int kind), wp_clear(int slot), wp_set_format(int slot, int);
extern int  wp_set_stop(int slot, int on, Str *error);
extern void wp_menu(void *), bp_menu(void *);
extern int *bp_list[2];                                             /* order shown: indices into bp_table */

extern int  wp_info(int slot, u32 *out);
extern Str *color_code(Str *, const u32 *color);

/* the look of the plugin's own Search screen: its windows, colours and small font */
extern u8   window_top[], window_bottom[];
extern void window_draw(void *), window_titled(void *, const Str *title), window_touch(void *, int down, const int *xy);
extern int  window_closed(void *);
extern void draw_small(const char *, int x, int *y, u32 color);     /* ASCII, 6 x 10 */
extern const u32 col_field, col_disabled, col_field_border, col_tab, col_silver, col_on, col_red, col_menu_text;

/* fields of the original structures */
extern u8 wp_slots[], bp_table[];
#define WP(i, o)  (*(volatile u32 *)(wp_slots + (i) * 0xad8 + (o)))
enum { W_ADDR = 0x18, W_SIZE = 0x1c, W_KIND = 0x20, W_HITS = 0x24, W_UNIQUE = 0x3c, W_FORMAT = 0xa40 };
#define WP_STOP(i) (wp_slots[(i) * 0xad8 + 0xa54])
#define BP(b, o)  (*(u32 *)((b) + (o)))
enum { B_ADDR = 0, B_CODE = 4, B_ON = 0x10, B_STOP = 0x12, B_HITS = 0x14, B_NOTIFY = 0xfc, B_DUMP = 0x104 };

static const u32 off_col = 0xff3b30ff, del_col = 0xc62828ff, black = 0x000000ff;

/* ---- buttons: drawn every frame, input is compared with the previous frame ---- */
enum { UI_NONE = -1, UI_BACK = -2, UI_PREV = -3, UI_NEXT = -4, UI_MAX = 24 };
typedef struct { short id, x, y, w, h; } Spot;
static struct { Spot s[UI_MAX]; int n, sel, active, touched, keys, x, y; } ui;

static void ui_reset(void) { ui.active = UI_NONE; ui.touched = 1; }
static int ui_at(int x, int y) {
    for (int i = 0; i < ui.n; i++) {
        Spot *s = &ui.s[i];
        if (x >= s->x && x < s->x + s->w && y >= s->y && y < s->y + s->h) return s->id;
    }
    return UI_NONE;
}
static void ui_move(int dx, int dy) {
    Spot *from = 0, *to = 0; int best = 0x7fffffff;
    for (int i = 0; i < ui.n; i++) if (ui.s[i].id == ui.sel) from = &ui.s[i];
    if (!from) { if (ui.n) ui.sel = ui.s[0].id; return; }
    for (int i = 0; i < ui.n; i++) {
        Spot *s = &ui.s[i];
        int x = (s->x * 2 + s->w) - (from->x * 2 + from->w), y = (s->y * 2 + s->h) - (from->y * 2 + from->h);
        int along = dx ? x * dx : y * dy, side = dx ? y : x;
        if (side < 0) side = -side;
        if (along <= 0 || (dx && side >= from->h)) continue;
        /* up and down: nearest row first, then the nearest button in it */
        int d = dx ? along : along * 1024 + side;
        if (d < best) { best = d; to = s; }
    }
    if (to) ui.sel = to->id;
}
static int ui_input(void) {
    int click = UI_NONE;
    scan_input();
    if (closing()) return UI_BACK;
    int p[2], down = touch_down();
    touch_pos(p);
    window_touch(window_bottom, down, p);
    if (window_closed(window_bottom)) return UI_BACK;               /* the red X */
    if (down) {
        ui.x = p[0]; ui.y = p[1];
        if (!ui.touched) { ui.active = ui_at(ui.x, ui.y); if (ui.active != UI_NONE) ui.sel = ui.active; ui.keys = 0; }
        ui.touched = 1;
    } else {
        if (ui.touched && ui.active != UI_NONE && ui_at(ui.x, ui.y) == ui.active) click = ui.active;
        ui.touched = 0; ui.active = UI_NONE;
    }
    u32 k = buttons_down;
    if (k & 2) return UI_BACK;
    if (k & 0x200) return UI_PREV;
    if (k & 0x900) return UI_NEXT;                                  /* R, or Y as in Search */
    if (k & 0xf00000f0) {
        ui.keys = 1;
        if (k & 0x40000040) ui_move(0, -1);
        else if (k & 0x80000080) ui_move(0, 1);
        else if (k & 0x20000020) ui_move(-1, 0);
        else ui_move(1, 0);
    }
    if (k & 1) { ui.keys = 1; for (int i = 0; i < ui.n; i++) if (ui.s[i].id == ui.sel) click = ui.sel; }
    if (click != UI_NONE) sound(1);
    return click;
}
static void box(int x, int y, int w, int h, u32 color) { fill_rect(x, y, w, h, &color, 1, 1); }
static void frame(int x, int y, int w, int h, u32 color, int t) { fill_rect(x, y, w, h, &color, 0, t); }
static void text(const char *s, int x, int y, int xmax, u32 color) { draw_text(0.0f, s, x, &y, xmax, color, 0, 0); }
/* inside fields, tabs and buttons, like in Search: its own 6 x 10 letters, and 10 x 11 Japanese ones in the same style */
static int small_width(const char *s) {
    int w = 0;
    for (; *s; s++) if ((*s & 0xc0) != 0x80) w += *s & 0x80 ? 10 : 6;
    return w;
}
static void small(const char *s, int x, int y, u32 color) {
    char t[2] = {0, 0};
    while (*s) {
        const u8 *p = (const u8 *)s;
        if (*p < 0x80) { int line = y; t[0] = *s++; if (t[0] != ' ') draw_small(t, x, &line, color); x += 6; continue; }
        int code = (p[0] & 15) << 12 | (p[1] & 63) << 6 | (p[2] & 63);
        for (int i = 0; i < (int)(sizeof small_font / sizeof *small_font); i++) if (small_font[i].code == code) {
            for (int r = 0; r < 11; r++) {
                u32 bits = small_font[i].row[r];
                for (int c = 0; c < 10; c++) if (bits >> c & 1) {
                    int n = 1; while (bits >> (c + n) & 1) n++;
                    box(x + c, y + r - 1, n, 1, color); c += n;
                }
            }
            break;
        }
        s += 3; x += 10;
    }
}
static void small_mid(const char *s, int cx, int y, u32 color) { small(s, cx - (small_width(s) >> 1), y, color); }

/* the grid of Search: labels at L, fields from FIELD to R, 16 high, one row every 20 */
enum { L = 30, FIELD = 150, R = 280, ROW = 16 };
#define LINE(n) (45 + 20 * (n))
static void ui_spot(int id, int x, int y, int w, int h) {
    if (ui.n < UI_MAX) { Spot *s = &ui.s[ui.n++]; s->id = id; s->x = x; s->y = y; s->w = w; s->h = h; }
    if (ui.keys && ui.sel == id) frame(x - 1, y - 1, w + 2, h + 2, col_on, 2);
}
static void ui_label(const char *s, int y) { text(s, L, y, R + 12, col_menu_text); }
/* white field; grey = nothing to do here */
static void ui_field(int id, const char *s, int enabled, int y) {
    box(FIELD, y, R - FIELD, ROW, id == ui.active ? col_tab : enabled ? col_field : col_disabled);
    small(s, FIELD + 5, y + 3, black);
    ui_spot(id, FIELD, y, R - FIELD, ROW);
}
static void ui_button(int id, const char *s, int x, int y, int w, u32 back, u32 color) {
    box(x, y, w, ROW, id == ui.active ? col_tab : back);
    small_mid(s, x + (w >> 1), y + 3, color);
    ui_spot(id, x, y, w, ROW);
}
/* like the Value / Pointer tabs: white = chosen */
static void ui_tab(int id, const char *s, int on, int x, int y, int w) {
    box(x, y, w, ROW, on ? col_white : col_tab);
    frame(x, y, w, ROW, id == ui.active ? col_on : col_silver, 1);
    small_mid(s, x + (w >> 1), y + 3, on ? black : col_silver);
    ui_spot(id, x, y, w, ROW);
}
static void round_box(int x, int y, int w, int h, u32 color, const u8 *corner, int r) {
    for (int i = 0; i < r; i++) {
        box(x + i, y + corner[i], 1, h - 2 * corner[i], color);
        box(x + w - 1 - i, y + corner[i], 1, h - 2 * corner[i], color);
    }
    if (w > 2 * r) box(x + r, y, w - 2 * r, h, color);
}
/* the whole row can be tapped; green outline = on, red = off */
static void ui_switch(int id, const char *label, int on, int y) {
    static const u8 r7[7] = {5, 3, 2, 1, 1, 0, 0}, r6[6] = {4, 2, 1, 1, 0, 0}, r4[4] = {3, 1, 1, 0};
    enum { W = 46, X = R - W };
    u32 c = on ? col_on : off_col;
    ui_label(label, y);
    round_box(X, y, W, 15, c, r7, 7);
    round_box(X + 1, y + 1, W - 2, 13, id == ui.active ? col_tab : black, r6, 6);
    round_box(on ? X + W - 13 : X + 4, y + 3, 9, 9, c, r4, 4);
    small(on ? "ON" : "OFF", on ? X + 13 : X + 20, y + 3, col_white);
    ui_spot(id, L - 2, y - 2, R - L + 4, ROW + 4);
}
static int ui_open(void) {
    int paused = pauses == 0;
    if (paused) pause_game(1);
    ui.n = 0; ui.keys = 0; ui_reset();
    return paused;
}
static void ui_close(int paused) {
    int home = closing(), m;
    scan_input();
    while (!closing() && buttons_held & 2) scan_input();
    if (!home && (m = menu_open())) {
        if (menu_keeps_top(m)) restore_screen(bottom_screen, 1); else restore_screens();
    }
    if (paused) resume_game(0);
}
static void ui_top(const char *title) {
    Str t; use_screen(1); str_make(&t, title); window_titled(window_top, &t); str_free(&t);
}
static void ui_bottom(void) { use_screen(0); window_draw(window_bottom); ui.n = 0; }

#define KEYS "\ue006 選ぶ  \ue000 決定  \ue004\ue005 切り替え  \ue001 戻る"

/* ---- answers for the original menus ---- */
static struct { int running, list, detail; } script;
static int answer(int *a) { int r = *a; *a = -1; return r; }
static void run_menu(void (*menu)(void *), int list, int detail) {
    script.running = 1; script.list = list; script.detail = detail;
    menu(0);
    script.running = 0;
    ui_reset();
}

/* ---- watchpoints ---- */
/* what is shown; stays when the watchpoint is off, unlike the original slot */
typedef struct { u32 addr, hits, unique; u8 on, format, kind, stop; } Watch;
static Watch wp[2] = {{0, 0, 0, 0, 3, 2, 0}, {0, 0, 0, 0, 3, 2, 0}};
static int wp_now;
static const char *const formats[] = {"1byte", "2byte", "3byte", "4byte", "Float", "String"};
static const char *const kinds[] = {"Read", "Write", "両方"};

static int wp_size(const Watch *w, u32 addr) {
    return w->format < 4 ? w->format + 1 : w->format == 4 ? 4 : 4 - (int)(addr & 3);
}
/* the slots are also used by the hex editor, the search and the watchpoint analysis */
static void wp_sync(void) {
    for (int i = 0; i < 2; i++) {
        Watch *w = &wp[i];
        if (!WP(i, W_KIND)) { w->on = 0; continue; }
        int f = WP(i, W_FORMAT);
        w->on = 1; w->addr = WP(i, W_ADDR); w->kind = WP(i, W_KIND); w->stop = WP_STOP(i);
        w->hits = WP(i, W_HITS); w->unique = WP(i, W_UNIQUE);
        w->format = f == 3 ? 4 : f == 4 ? 5 : WP(i, W_SIZE) - 1;
    }
}
/* used instead of the original: a slot without a remembered address first */
int hook_free_slot(void) {
    for (int i = 0; i < 2; i++) if (!WP(i, W_KIND) && !wp[i].addr) return i;
    for (int i = 0; i < 2; i++) if (!WP(i, W_KIND)) return i;
    return -1;
}
static void wp_off(int i) {
    u32 hits = WP(i, W_HITS), unique = WP(i, W_UNIQUE);
    wp_clear(i);
    WP(i, W_HITS) = hits; WP(i, W_UNIQUE) = unique;                 /* the records themselves are not cleared */
}
static void wp_on(int i) {
    static const u8 original[] = {0, 1, 2, 2, 3, 4};
    Watch w = wp[i]; Str e;
    if (WP(i, W_KIND)) wp_clear(i);
    wp_set(i, w.addr, wp_size(&w, w.addr), w.kind);
    wp_set_format(i, original[w.format]);
    if (w.stop) {
        str_make(&e, "");
        if (!wp_set_stop(i, 1, &e)) ask(&e, 0); else str_free(&e);
        ui_reset();
    }
}
static int wp_fits(const Watch *w) {
    if (!w->addr) return 1;
    if (!readable(w->addr, 3)) { say("有効なアドレスではありません。"); return 0; }
    if ((w->addr & 3) + wp_size(w, w->addr) <= 4) return 1;
    say("4 バイト境界をまたぐので、この組み合わせでは監視できません。\n\n"
        "2byte: 末尾が 0~2、4~6、8~A、C~E\n3byte: 末尾が 0、1、4、5、8、9、C、D\n4byte・Float: 末尾が 0、4、8、C");
    return 0;
}
static void wp_change(int i, const Watch *w) {                      /* changed settings: used at once when on */
    if (!wp_fits(w)) { ui_reset(); return; }
    int on = w->on;
    wp[i] = *w;
    if (on) wp_on(i);
}
static void wp_address(int i) {
    u32 b[8], a = wp[i].addr; Str t; int r;
    str_make(&t, "ウォッチポイントのアドレス");
    number_make(b, &t); r = number_ask(b, &a, a); number_free(b);
    str_free(&t); ui_reset();
    if (r < 0 || !a) return;
    Watch w = wp[i];
    if (!w.addr) { w.on = 1; w.format = a & 1 ? 0 : a & 2 ? 1 : 3; } /* first address: starts at once, 4 bytes if possible */
    if (a != w.addr) { w.addr = a; if (!w.on) { w.hits = w.unique = 0; WP(i, W_UNIQUE) = 0; } wp_change(i, &w); }
}
static void wp_hits(int i) {
    Watch *w = &wp[i];
    if (!w->unique) { say("まだ一度もヒットしていません。"); ui_reset(); return; }
    int off = !WP(i, W_KIND);
    if (off) {                                                      /* only shown as used, the hardware stays off */
        WP(i, W_ADDR) = w->addr; WP(i, W_SIZE) = wp_size(w, w->addr); WP(i, W_KIND) = w->kind;
    }
    run_menu(wp_menu, i && wp[0].addr ? 2 : 1, 2);
    if (off && WP(i, W_KIND)) WP(i, W_KIND) = 0;
}
enum { TAB = 1, ON = 4, ADDR, STOP, HITS, HEX, DEL, CALLBACK, FORMAT = 20, KIND = 30 };

static void wp_event(int id) {
    int i = wp_now; Watch w = wp[i];
    if (id == UI_PREV || id == UI_NEXT) wp_now = !i;
    else if (id == TAB || id == TAB + 1) wp_now = id - TAB;
    else if (id == ON) {
        if (w.on) wp_off(i);
        else if (!w.addr) wp_address(i);
        else { w.on = 1; wp_change(i, &w); }
    } else if (id == ADDR) wp_address(i);
    else if (id >= FORMAT && id < FORMAT + 6) { if (w.format != id - FORMAT) { w.format = id - FORMAT; wp_change(i, &w); } }
    else if (id >= KIND && id < KIND + 3) { if (w.kind != id - KIND + 1) { w.kind = id - KIND + 1; wp_change(i, &w); } }
    else if (id == STOP) {
        if (w.on) {
            Str e; str_make(&e, "");
            if (!wp_set_stop(i, !w.stop, &e)) { ask(&e, 0); ui_reset(); } else str_free(&e);
        } else wp[i].stop ^= 1;
    } else if (id == HITS) wp_hits(i);
    else if (id == HEX) { if (w.addr) hex_editor(w.addr, 1); else say("先にアドレスを入力してください。"); ui_reset(); }
    else if (id == DEL && w.addr) {
        Str t; format(&t, "WP%d のアドレスを削除しますか？\n\n%08X", i, w.addr);
        if (ask(&t, 2)) { wp_clear(i); WP(i, W_UNIQUE) = 0; w = (Watch){0}; w.format = 3; w.kind = 2; wp[i] = w; }
        ui_reset();
    }
}
static void wp_value(Str *s, const Watch *w) {
    if (!w->addr || !readable(w->addr, 3)) { str_make(s, w->addr ? "?" : ""); return; }
    const u8 *p = (const u8 *)w->addr; int n = wp_size(w, w->addr); u32 v = 0;
    for (int i = 0; i < n; i++) v |= (u32)p[i] << 8 * i;
    if (w->format == 4) { float f; __builtin_memcpy(&f, &v, 4); format(s, "%g", (double)f); }
    else if (w->format == 5) {
        char t[5];
        for (int i = 0; i < 4; i++) t[i] = i >= n ? 0 : p[i] >= 0x20 && p[i] < 0x7f ? p[i] : '.';
        t[4] = 0; format(s, "\"%s\"", t);
    } else format(s, "%0*X", n * 2, v);
}
static void wp_draw(void) {
    Str s; const Watch *w = &wp[wp_now];
    ui_top("ウォッチポイント管理");
    for (int i = 0, y = 52; i < 2; i++, y += 42) {
        const Watch *v = &wp[i];
        if (i == wp_now) frame(36, y - 5, 328, 38, col_silver, 1);
        box(42, y + 1, 8, 8, v->on ? col_on : v->addr ? off_col : col_disabled);
        if (v->addr) format(&s, "WP%d: %08X  %s  %s", i, v->addr, formats[v->format], kinds[v->kind - 1]);
        else format(&s, "WP%d: 未設定", i);
        text(s.s, 56, y - 3, 360, col_menu_text); str_free(&s);
        if (v->addr) {
            Str t; wp_value(&t, v);
            format(&s, "値: %s  ヒット: %u 回", t.s, v->hits); str_free(&t);
            text(s.s, 56, y + 13, 360, col_silver); str_free(&s);
        }
    }
    text("OFF にしても、アドレスとヒットは残ります。", 40, 141, 360, col_silver);
    text("設定の変更か ON で、ヒットは 0 に戻ります。", 40, 157, 360, col_silver);
    text(KEYS, 40, 194, 360, col_menu_text);

    ui_bottom();
    ui_tab(TAB, "WP0", !wp_now, 28, 24, 60);
    ui_tab(TAB + 1, "WP1", wp_now, 90, 24, 60);
    text("\ue003", 156, 24, 180, col_menu_text);
    ui_switch(ON, "ウォッチポイント:", w->on, LINE(0));
    ui_label("アドレス:", LINE(1));
    if (w->addr) format(&s, "%08X", w->addr); else str_make(&s, "タップして入力");
    ui_field(ADDR, s.s, 1, LINE(1)); str_free(&s);
    for (int i = 0; i < 6; i++) ui_tab(FORMAT + i, formats[i], i == w->format, L + 42 * i, LINE(2), 40);
    ui_label("アクセス:", LINE(3));
    for (int i = 0; i < 3; i++) ui_tab(KIND + i, kinds[i], i == w->kind - 1, 100 + 61 * i, LINE(3), 58);
    ui_switch(STOP, "止めてウォッチポイント解析:", w->stop, LINE(4));
    ui_button(HITS, "", L, LINE(5) + 2, R - L, w->unique ? col_field : col_disabled, black);
    format(&s, "ヒットしたアドレス (%u)", w->unique); small(s.s, L + 6, LINE(5) + 5, black); str_free(&s);
    for (int i = 0; i < 5; i++) box(195 + i, LINE(5) + 6 + i, 1, 9 - 2 * i, black);
    small("一覧へ飛ぶ", 206, LINE(5) + 5, black);
    ui_button(HEX, "HEXエディターで開く", L, 195, 134, w->addr ? col_field : col_disabled, black);
    ui_button(DEL, "アドレスを削除", 168, 195, 112, w->addr ? del_col : col_disabled, w->addr ? col_white : black);
}
static void wp_screen(void) {
    int paused = ui_open();
    ui.sel = ON;
    for (;;) {
        wp_sync();
        int id = ui_input();
        if (id == UI_BACK) break;
        if (id != UI_NONE) {
            int had = wp[wp_now].addr != 0;
            wp_event(id); wp_sync();
            if (closing() || (id == DEL && had && !wp[wp_now].addr)) break;
        }
        wp_draw(); end_frame(0);
    }
    ui_close(paused);
}
/* the list also has the watchpoints that are off: green = on, red = off, like the breakpoints */
static int wp_listed;
int hook_wp_info(int i, u32 *out) {
    if (!script.running) wp_sync();
    wp_listed = i;
    if (wp_info(i, out)) return 1;
    const Watch *w = &wp[i];
    if (!w->addr) return 0;
    out[0] = w->addr; out[1] = wp_size(w, w->addr); out[2] = w->kind; out[3] = 2; *(u8 *)(out + 4) = w->stop;
    return 1;
}
Str *hook_wp_color(Str *s, const u32 *unused) { return color_code(s, wp[wp_listed].on ? &col_on : &col_red); }
int hook_wp_list(void *menu) {
    if (script.running) return answer(&script.list);
    int r = list_choose(menu);
    if (r > 0) wp_now = r == 2 || !wp[0].addr;
    if (r) return r;
    int i = hook_free_slot();                                       /* add: the address, then the screen */
    if (i < 0 || wp[i].addr) say("追加できるアドレスは2個までです。");
    else { wp_address(i); wp_sync(); if (wp[i].addr) { wp_now = i; wp_screen(); } }
    return 99;                                                      /* not in the list: it is built again */
}
int hook_wp_detail(void *menu) {
    if (script.running) return answer(&script.detail);
    wp_screen();
    return -1;
}

/* ---- breakpoints ---- */
static int bp_now;
static int bp_count(void) { return bp_list[1] - bp_list[0]; }

static void bp_event(int id) {
    int n = bp_count(), i = bp_now + 1;
    if (id == TAB || id == UI_NEXT) bp_now = bp_now + 1 < n ? bp_now + 1 : 0;
    else if (id == UI_PREV) bp_now = bp_now ? bp_now - 1 : n - 1;
    else if (id == ON) run_menu(bp_menu, i, 0);
    else if (id == STOP) run_menu(bp_menu, i, 1);
    else if (id == CALLBACK) run_menu(bp_menu, i, 2);
    else if (id == HITS) run_menu(bp_menu, i, 3);
    else if (id == DEL) run_menu(bp_menu, i, 4);
}
static void bp_draw(void) {
    Str s; int n = bp_count();
    if (bp_now >= n) bp_now = n ? n - 1 : 0;
    ui_top("ブレークポイント管理");
    int first = bp_now < 8 ? 0 : bp_now - 7;
    for (int i = first, y = 49; i < n && i < first + 8; i++, y += 18) {
        const u8 *b = bp_table + bp_list[0][i] * 0x150;
        if (i == bp_now) frame(36, y - 4, 328, 18, col_silver, 1);
        format(&s, "%d: %08X  %s  ヒット: %u 回", i + 1, BP(b, B_ADDR), b[B_STOP] ? "止める" : "止めない", BP(b, B_HITS));
        box(42, y + 1, 8, 8, b[B_ON] ? col_on : off_col);
        text(s.s, 56, y - 3, 360, i == bp_now ? col_menu_text : col_silver); str_free(&s);
    }
    text(KEYS, 40, 196, 360, col_menu_text);

    ui_bottom();
    const u8 *b = bp_table + bp_list[0][bp_now] * 0x150;
    format(&s, "BP %d/%d", bp_now + 1, n); ui_tab(TAB, s.s, 1, 28, 24, 60); str_free(&s);
    text("\ue003", 94, 24, 120, col_menu_text);
    ui_switch(ON, "ブレークポイント:", b[B_ON], LINE(0));
    ui_label("アドレス:", LINE(1));
    format(&s, "%08X", BP(b, B_ADDR)); small(s.s, FIELD + 5, LINE(1) + 3, col_menu_text); str_free(&s);
    ui_label("元の命令:", LINE(2));
    format(&s, "%08X", BP(b, B_CODE)); small(s.s, FIELD + 5, LINE(2) + 3, col_menu_text); str_free(&s);
    ui_switch(STOP, "ヒットしたら止める:", b[B_STOP], LINE(3));
    int notify = BP(b, B_NOTIFY) != 0, dump = b[B_DUMP];
    ui_label("コールバック設定:", LINE(4));
    format(&s, "%s%s%s", notify ? "通知" : "", notify && dump ? " / " : "", dump ? "ダンプ" : notify ? "" : "なし");
    ui_field(CALLBACK, s.s, 1, LINE(4)); str_free(&s);
    ui_label("最後のヒット情報:", LINE(5));
    format(&s, "%u 回", BP(b, B_HITS)); ui_field(HITS, s.s, BP(b, B_HITS), LINE(5)); str_free(&s);
    ui_button(DEL, "ブレークポイントを削除", 80, 195, 160, del_col, col_white);
}
static void bp_screen(void) {
    int paused = ui_open(), n = bp_count();
    ui.sel = ON;
    while (n && bp_now < n) {
        int id = ui_input();
        if (id == UI_BACK) break;
        if (id != UI_NONE) { bp_event(id); if (closing() || bp_count() != n) break; }
        bp_draw(); end_frame(0);
    }
    ui_close(paused);
}
int hook_bp_list(void *menu) {
    if (script.running) return answer(&script.list);
    int r = list_choose(menu);
    if (r > 0) bp_now = r - 1;
    return r;
}
int hook_bp_detail(void *menu) {
    if (script.running) return answer(&script.detail);
    bp_screen();
    return -1;
}
