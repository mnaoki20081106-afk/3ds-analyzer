/* Flick input for the plugin's own keyboard (JpKeyboard), the flattened main menu, and the
 * import of Action Replay codes from the repository.
 *
 * Built by build.sh as a flat binary that patch_yota.py appends after .bss. It calls the
 * original functions of v2.7.0 by address (sdk.ld) and is entered through the hooks that
 * patch_yota.py writes: see hook_* below.
 *
 * Faces (index into flick_faces): 0 kana, 1 katakana, 2/3 letters, 4/5 symbols, 6 numbers.
 */
typedef unsigned int u32; typedef unsigned short u16; typedef unsigned char u8;
typedef unsigned long long u64;
typedef struct { const char *s; u32 len; u32 buf[4]; } Str;         /* std::string    */
typedef struct { u32 *s; u32 len; u32 buf[4]; } Str32;              /* std::u32string */
typedef struct { u8 type, pad[3]; int a, b; } Event;                /* 0 press 1 hold 2 release, 5 6 7 touch */
typedef struct { u8 *begin, *end, *cap; } Vec;

/* ---- original functions and variables ---- */
extern int   ev_pop(void *queue, Event *);
extern void  key_icon(Vec *, const int *code, void (*draw)(int, int, int), const int *rect);
extern void  key_label(Vec *, const Str *, int x, int y, int w, int h, int code);
extern int   insert_text(u8 *kb, const Str32 *);                    /* goes on with the kana being converted */
extern int   insert_plain(u8 *kb, const Str32 *);
extern void  commit_kana(u8 *kb), text_changed(u8 *kb), move_cursor(u8 *kb, int), set_face(u8 *kb, int);
extern void  select_key(u8 *kb, void *key), sound(int);
extern void  fill_rect(int x, int y, int w, int h, const u32 *color, int fill, int border);
extern int   draw_text(float scale, const char *, int x, int *y, int xmax, u32 color, const char *, int);
extern float text_width(const char *);
extern u64   ticks(void);
extern void  icon_delete(int, int, int), icon_enter(int, int, int), icon_shift(int, int, int);
extern void  variants_init(void);
extern u32   options_get(void);
extern void  options_set(u32);
extern void *entry_name(void *entry);
extern void  str_move(void *dst, Str *src), str_free(Str *), str_make(Str *, const char *);
extern void  toast(Str *, const u32 *, const u32 *);
extern void *new_(u32);
extern void  entry_make(void *entry, const Str *name, int, void (*fn)(void *), const Str *note);
extern void  folder_add_entry(void *folder, void *entry), menu_append(void *folder, void *item, int);
extern int   touch_down(void);
extern u32   buttons_held;
extern const u32 col_bg, col_border, col_sel, col_white, col_black, col_text, col_mark;
extern int  *variants_begin, *variants_end;                         /* {base, daku, handaku, small} */

#define I(o)  (*(int *)(kb + (o)))
#define B(o)  (kb[o])
#define FACE    B(0x38)
#define TEXT    (*(int **)(kb + 0x60))
#define LENGTH  I(0x64)
#define CURSOR  I(0x78)
#define SELKEY  (*(u8 **)(kb + 0xb8))
#define COMPOSE I(0xd0)
#define POPUP   B(0x1b0)

Vec flick_faces[7];                                                 /* replaces the original array of 6 */

enum { NONE, CYCLE = 0xf001, DAKU, HANDAKU, SMALL, LEFT, RIGHT, SPACE, NUMBERS };
enum { KANA_FACE = -0x6e, KATA_FACE = -0x6f, ABC_FACE = -0x70, SYM_FACE = -0x71, SHIFT = -0x68,
       ENTER = -0x6d, NET = -0x6c, CHAR = 0x12345678, FLICK = 0x46000000 };

/* centre, left, up, right, down; hint is drawn small-print style above/below the label */
typedef struct { u16 c[5]; const char *label, *hint; const u16 *taps; } Flick;
#define T(s) (const u16 *)u##s
static const Flick keys[] = {
    /* 0: kana */
    {{u'あ',u'い',u'う',u'え',u'お'}, "あ", 0, T("あいうえおぁぃぅぇぉ")},
    {{u'か',u'き',u'く',u'け',u'こ'}, "か", 0, T("かきくけこ")},
    {{u'さ',u'し',u'す',u'せ',u'そ'}, "さ", 0, T("さしすせそ")},
    {{u'た',u'ち',u'つ',u'て',u'と'}, "た", 0, T("たちつてとっ")},
    {{u'な',u'に',u'ぬ',u'ね',u'の'}, "な", 0, T("なにぬねの")},
    {{u'は',u'ひ',u'ふ',u'へ',u'ほ'}, "は", 0, T("はひふへほ")},
    {{u'ま',u'み',u'む',u'め',u'も'}, "ま", 0, T("まみむめも")},
    {{u'や',u'「',u'ゆ',u'」',u'よ'}, "や", 0, T("やゆよゃゅょ")},
    {{u'ら',u'り',u'る',u'れ',u'ろ'}, "ら", 0, T("らりるれろ")},
    {{u'わ',u'を',u'ん',u'ー',u'~'}, "わ", 0, T("わをんー")},
    {{u'、',u'。',u'？',u'！',u'…'}, "、。?!", 0, T("、。？！")},
    {{CYCLE,DAKU,SMALL,HANDAKU,0}, "゛゜小", 0, 0},
    /* 12: numbers */
    {{'1',u'☆',u'♪',u'→',0}, "1", "☆♪→", 0},
    {{'2',u'￥','#','@',0}, "2", "￥#@", 0},
    {{'3','%','&','\'',0}, "3", "%&'", 0},
    {{'4',u'○','*',u'・',0}, "4", "○*・", 0},
    {{'5','+','-','/',0}, "5", "+-/", 0},
    {{'6','<','=','>',0}, "6", "<=>", 0},
    {{'7',u'「',u'」',':',0}, "7", "「」:", 0},
    {{'8',u'〒',u'※',u'★',0}, "8", "〒※★", 0},
    {{'9',';','!','?',0}, "9", ";!?", 0},
    {{'(',')','[',']',0}, "()[]", 0, 0},
    {{'0','~',u'…','&',0}, "0", "~…&", 0},
    {{'.',',','-','/',0}, ".,-/", 0, 0},
    /* 24: commands */
    {{SPACE,LEFT,0,RIGHT,0}, "空白", "← →", 0},
    {{NUMBERS,0,0,0,0}, "123", 0, 0},
#define SPACE_KEY 24
#define NUM_KEY   25
#define ABC_KEY   26
};
/* letters: 26 small, 26 capital, built from these: letter, up, down (the symbols of the original sheet) */
static const char abc[26][3] = {
    {'q','1',0},{'w','2',0},{'e','3',0},{'r','4',0},{'t','5',0},{'y','6',0},{'u','7',0},{'i','8',0},{'o','9',0},{'p','0',0},
    {'a','@','-'},{'s','#','+'},{'d','%','='},{'f','*',0},{'g','&',0},{'h','"',0},{'j','.',','},{'k','!',0},{'l','?',0},
    {'z','/',0},{'x',':',0},{'c',';',0},{'v','(',0},{'b',')',0},{'n','_',0},{'m','\'',0}};

static u8 *kb_now;                                                  /* keyboard whose events were handled last */
static struct {
    u8 on, button, dir;                                             /* 0 centre 1 left 2 up 3 right 4 down */
    int id, x, y; u8 *key;
    int tap_id, tap_pos, tap_at; u64 tap_time;                      /* last tap, for repeated tapping */
} f;

#define OPT_TAP (1u << 30)                                          /* spare bit of the saved start-up options */

static void letters_of(int id, u16 c[5]) {
    if (id < ABC_KEY) { for (int i = 0; i < 5; i++) c[i] = keys[id].c[i]; return; }
    int capital = id >= ABC_KEY + 26;
    const char *a = abc[id - ABC_KEY - (capital ? 26 : 0)];
    c[0] = capital ? a[0] - 32 : a[0]; c[1] = 0; c[2] = a[1]; c[3] = 0; c[4] = a[2];
}
static int kata(int c) { return c >= 0x3041 && c <= 0x3096 ? c + 0x60 : c; }

static char *utf8(char *p, u32 c) {
    if (c < 0x80) *p++ = c;
    else if (c < 0x800) { *p++ = 0xc0 | c >> 6; *p++ = 0x80 | (c & 63); }
    else { *p++ = 0xe0 | c >> 12; *p++ = 0x80 | (c >> 6 & 63); *p++ = 0x80 | (c & 63); }
    *p = 0; return p;
}

/* ---- key faces ---- */
static void text_mid(const char *s, int cx, int y, u32 color) {
    int w = (int)text_width(s), x = cx - w / 2;
    draw_text(0.0f, s, x, &y, x + w + 4, color, 0, 0);
}
static int flick_id(const u8 *key) {
    int code = *(int *)(key + 4);
    return key[0x2f] && (code & ~0xff) == FLICK ? code & 0xff : -1;
}
static u32 dimmed(u32 text, u32 back) {                             /* RGBA bytes, two thirds text */
    u32 r = 0;
    for (int i = 0; i < 32; i += 8) r |= (((text >> i & 255) * 2 + (back >> i & 255)) * 85 >> 8 & 255) << i;
    return r;
}
/* icon callback: only gets the position, which identifies the key on the current face */
static void draw_flick_key(int ix, int iy, int unused) {
    extern const u32 key_colors[4], key_colors_pressed[4];          /* background, -, text */
    if (!kb_now) return;
    Vec *v = &flick_faces[kb_now[0x38]];
    for (u8 *k = v->begin; k != v->end; k += 0x34) {
        int id = flick_id(k);
        if (id < 0 || *(u16 *)(k + 0x28) != ix || *(u16 *)(k + 0x2a) != iy) continue;
        const int *r = (const int *)(k + 0x14);
        const u32 *col = k[0x2c] ? key_colors_pressed : key_colors;
        int cx = r[0] + r[2] / 2, mid = r[1] + r[3] / 2;
        char label[24]; const char *hint = 0; char h[8];
        if (id >= ABC_KEY) {
            u16 c[5]; letters_of(id, c);
            utf8(label, c[0]); utf8(h, c[2]); hint = h;
            text_mid(hint, cx, r[1] + 2, dimmed(col[2], col[0]));
            text_mid(label, cx, r[1] + r[3] - 19, col[2]);
            return;
        }
        const char *s = keys[id].label; char *p = label;
        if (kb_now[0x38] == 1 && id < 10) p = utf8(p, kata(keys[id].c[0]));
        else while ((*p = *s++)) p++;
        hint = keys[id].hint;
        if (hint) {
            text_mid(label, cx, r[1] + 2, col[2]);
            text_mid(hint, cx, r[1] + r[3] - 18, dimmed(col[2], col[0]));
        } else text_mid(label, cx, mid - 8, col[2]);
        return;
    }
}

static void flick_key(Vec *v, int id, int x, int y, int w, int h) {
    int code = FLICK | id, r[4] = {x + 1, y + 1, w - 2, h - 2};        /* small gap between keys */
    key_icon(v, &code, draw_flick_key, r);
}
static void icon_key(Vec *v, int code, void (*fn)(int, int, int), int x, int y, int w, int h) {
    int r[4] = {x + 1, y + 1, w - 2, h - 2};        /* small gap between keys */
    key_icon(v, &code, fn, r);
    if (code == ENTER) *(int *)(v->end - 0x34 + 0x24) = 1;          /* click sound, as in the original */
}
static void label_key(Vec *v, int code, const char *s, int x, int y, int w, int h) {
    Str t; t.s = s; t.len = 0;
    while (s[t.len]) t.len++;
    key_label(v, &t, x + 1, y + 1, w - 2, h - 2, code);
}

enum { X0 = 20, Y0 = 68, W = 56, H = 38 };
static void twelve(Vec *v, int first, int corner_l, const char *corner_ls, int corner_r, const char *corner_rs) {
    static const u8 grid[2][12] = {{0,1,2, 3,4,5, 6,7,8, 11,9,10}, {0,1,2, 3,4,5, 6,7,8, 9,10,11}};
    for (int i = 0; i < 12; i++)
        flick_key(v, first + grid[first != 0][i], X0 + W * (1 + i % 3), Y0 + H * (i / 3), W, H);
    label_key(v, SYM_FACE, "記号", X0, Y0, W, H);
    label_key(v, corner_l, corner_ls, X0, Y0 + 3 * H, W / 2, H);
    label_key(v, corner_r, corner_rs, X0 + W / 2, Y0 + 3 * H, W / 2, H);
    icon_key(v, 8, icon_delete, X0 + 4 * W, Y0, W, H);
    flick_key(v, SPACE_KEY, X0 + 4 * W, Y0 + H, W, H);
    icon_key(v, ENTER, icon_enter, X0 + 4 * W, Y0 + 2 * H, W, 2 * H);
}
/* instead of the original kana sheet; katakana = 0 or 1. The kana one also makes the number pad. */
void hook_build_kana(Vec *v, int katakana) {
    if (katakana) twelve(v, 0, NET, "\ue00d", KANA_FACE, "かな");
    else          twelve(v, 0, NET, "\ue00d", KATA_FACE, "カナ");
    flick_key(v, NUM_KEY, X0, Y0 + H, W, H);
    label_key(v, ABC_FACE, "あA", X0, Y0 + 2 * H, W, H);
    if (katakana) return;
    v = &flick_faces[6];
    twelve(v, 12, KATA_FACE, "カナ", ABC_FACE, "ABC");
    label_key(v, KANA_FACE, "かな", X0, Y0 + H, W, 2 * H);
}
void hook_build_letters(Vec *v, int capital) {
    int id = ABC_KEY + (capital ? 26 : 0);
    for (int i = 0; i < 26; i++) {
        int row = i < 10 ? 0 : i < 19 ? 1 : 2;
        int x = row == 0 ? X0 + 28 * i : row == 1 ? X0 + 14 + 28 * (i - 10) : X0 + 42 + 28 * (i - 19);
        flick_key(v, id + i, x, Y0 + H * row, 28, H);
    }
    icon_key(v, SHIFT, icon_shift, X0, Y0 + 2 * H, 42, H);
    icon_key(v, 8, icon_delete, X0 + 238, Y0 + 2 * H, 42, H);
    label_key(v, KANA_FACE, "あA", X0, Y0 + 3 * H, 42, H);
    flick_key(v, NUM_KEY, X0 + 42, Y0 + 3 * H, 42, H);
    label_key(v, SYM_FACE, "記号", X0 + 84, Y0 + 3 * H, 42, H);
    flick_key(v, SPACE_KEY, X0 + 126, Y0 + 3 * H, 98, H);
    icon_key(v, ENTER, icon_enter, X0 + 224, Y0 + 3 * H, 56, H);
}
/* SELECT: kana, katakana, letters, symbols, numbers */
void hook_next_face(u8 *kb, int face) {
    if (FACE == 4 || FACE == 5) face = 6;
    set_face(kb, face);
}

/* ---- input ---- */
/* what = CYCLE, DAKU, HANDAKU or SMALL: change the kana before the cursor */
static int transform(u8 *kb, int what) {
    int pos = CURSOR - 1;
    if (pos < 0 || pos >= LENGTH) return 0;
    int c = TEXT[pos], order[4], n = 0, at = 0, r = 0;
    variants_init();
    for (int *t = variants_begin; t != variants_end; t += 4) {
        if (!c || (c != t[0] && c != t[1] && c != t[2] && c != t[3])) continue;
        int base = t[0];
        int small_first = base == u'つ' || base == u'ツ' || base == u'う' || base == u'ウ';
        order[n++] = base;
        if (small_first && t[3]) order[n++] = t[3];
        if (t[1]) order[n++] = t[1];
        if (t[2]) order[n++] = t[2];
        if (!small_first && t[3]) order[n++] = t[3];
        while (at < n - 1 && order[at] != c) at++;
        r = what == CYCLE ? order[at + 1 < n ? at + 1 : 0] : t[what - CYCLE];
        if (r && r == c) r = base;
        break;
    }
    if (!r) return 0;
    B(0x14c) = 0;
    TEXT[pos] = r;
    if (COMPOSE > 0) B(0xd4) = 1;
    return 1;
}
static int put(u8 *kb, int c, int plain) {
    Str32 s; s.s = s.buf; s.len = 1; s.buf[0] = c; s.buf[1] = 0; s.buf[2] = 0;
    return plain ? insert_plain(kb, &s) : insert_text(kb, &s);
}

static void finish(u8 *kb, int accept) {
    int id = f.id, dir = f.dir, ok = 0;
    f.on = 0; POPUP = 0; I(0x1b8) = 0;
    if (f.key) f.key[0x2c] = f.key[0x2d] = f.key[0x2e] = 0;
    if (!accept) { sound(2); return; }
    u16 c[5]; letters_of(id, c);
    int ch = c[dir] ? c[dir] : c[0], tap = -1;
    int kana = FACE < 2 && id < 11;
    if (kana && !dir && keys[id].taps && options_get() & OPT_TAP) {
        /* repeated tapping: replace the letter just typed by the next one of the key */
        const u16 *t = keys[id].taps; int n = 0;
        while (t[n]) n++;
        tap = 0;
        if (f.tap_id == id && f.tap_pos == CURSOR && CURSOR > 0 && CURSOR <= LENGTH &&
            ticks() - f.tap_time < 1200ull * 268112) {
            int step = f.tap_at + 1 < n ? f.tap_at + 1 : 0;
            int old = t[f.tap_at], next = t[step];
            if (FACE == 1) { old = kata(old); next = kata(next); }
            if (TEXT[CURSOR - 1] == old) {
                tap = step;
                TEXT[CURSOR - 1] = next;
                B(0x14c) = 0;
                if (COMPOSE > 0) B(0xd4) = 1;
                ok = 1;
            }
        }
    }
    if (!ok) switch (ch) {
        case CYCLE: case DAKU: case HANDAKU: case SMALL: ok = transform(kb, ch); break;
        case LEFT:    move_cursor(kb, -1); sound(4); f.tap_id = -1; return;
        case RIGHT:   move_cursor(kb, 1);  sound(4); f.tap_id = -1; return;
        case NUMBERS: set_face(kb, 6);     sound(4); f.tap_id = -1; return;
        case SPACE:   commit_kana(kb); ok = put(kb, ' ', 1); break;
        default:      ok = put(kb, FACE == 1 ? kata(ch) : ch, 0);
    }
    f.tap_id = ok && tap >= 0 ? id : -1; f.tap_at = tap; f.tap_pos = CURSOR; f.tap_time = ticks();
    sound(ok ? 4 : 2);
    if (ok) text_changed(kb);
}
static void begin(u8 *kb, u8 *key, int id, int x, int y, int button) {
    f.on = 1; f.button = button; f.dir = 0; f.id = id; f.key = key; f.x = x; f.y = y;
    POPUP = 1; I(0x1b8) = 0;                                        /* the other keys rest meanwhile */
    key[0x2c] = 1;
    sound(3);
}
/* instead of popping an event from the queue (a local of the keyboard function, 0x40 bytes before
   its state): handles everything about flick keys and passes the other events on */
int hook_event(u8 *queue, Event *e) {
    u8 *kb = queue + 0x40;
    if (kb_now != kb) { kb_now = kb; f.on = 0; f.tap_id = -1; }
    while (ev_pop(queue, e)) {
        if (f.on) {
            if (f.button) {
                if (e->type < 2) {
                    int a = e->a;
                    if (a & 0x20000020) f.dir = 1;
                    else if (a & 0x40000040) f.dir = 2;
                    else if (a & 0x10000010) f.dir = 3;
                    else if (a & (int)0x80000080) f.dir = 4;
                    else if (e->type == 0 && a & 2) finish(kb, 0);
                } else if (e->type == 2 && e->a & 1) finish(kb, 1);
            } else if (e->type == 6) {
                int dx = e->a - f.x, dy = e->b - f.y, ax = dx < 0 ? -dx : dx, ay = dy < 0 ? -dy : dy;
                f.dir = ax < 12 && ay < 12 ? 0 : ax >= ay ? (dx < 0 ? 1 : 3) : (dy < 0 ? 2 : 4);
            } else if (e->type == 7) finish(kb, 1);
            else if (e->type == 0 && e->a & 2) finish(kb, 0);
            continue;
        }
        if (POPUP || B(0xfc) || B(0x200)) return 1;                 /* original popup, candidate list, wait for release */
        if (e->type == 5) {
            Vec *v = &flick_faces[FACE];
            u8 *k = v->begin;
            for (; k != v->end; k += 0x34) {
                const int *r = (const int *)(k + 0x14);
                if (flick_id(k) >= 0 && e->a >= r[0] - 1 && e->a <= r[0] + r[2] && e->b >= r[1] - 1 && e->b <= r[1] + r[3]) break;
            }
            if (k == v->end) return 1;
            select_key(kb, 0);
            I(0x1dc) = I(0x1e0) = -1;
            begin(kb, k, flick_id(k), e->a, e->b, 0);
            continue;
        }
        if (e->type == 0 && e->a == 1 && SELKEY && I(0x1dc) < 0 && flick_id(SELKEY) >= 0) {
            begin(kb, SELKEY, flick_id(SELKEY), 0, 0, 1);
            continue;
        }
        return 1;
    }
    /* released without an event (for example after the HOME menu) */
    if (f.on && (f.button ? !(buttons_held & 1) : !touch_down())) finish(kb, 1);
    return 0;
}
/* after the keys: thin outlines, then the cross while a flick key is held (instead of the original popup,
   a row of letters); 0 = go on with the original */
int hook_draw_popup(u8 *kb) {
    Vec *v = &flick_faces[FACE];
    if (FACE != 4 && FACE != 5 && !B(0xfc))
        for (u8 *k = v->begin; k != v->end; k += 0x34) {
            const int *r = (const int *)(k + 0x14);
            if (!k[0x30]) fill_rect(r[0], r[1], r[2], r[3], &col_border, 0, 1);
        }
    if (FACE == 4 || FACE == 5) fill_rect(0x80, 0xd6, 0x16, 2, &col_mark, 1, 1);   /* as in the original */
    if (!f.on || kb != kb_now) return 0;
    if (f.id == NUM_KEY) return 1;
    u16 c[5]; letters_of(f.id, c);
    enum { CW = 26, CH = 26 };
    const int *r = (const int *)(f.key + 0x14);
    int cx = r[0] + r[2] / 2, cy = r[1] + r[3] / 2;
    if (c[1] && cx < CW + CW / 2 + 2) cx = CW + CW / 2 + 2;
    if (c[3] && cx > 318 - CW - CW / 2) cx = 318 - CW - CW / 2;
    if (c[4] && cy > 238 - CH - CH / 2) cy = 238 - CH - CH / 2;
    static const signed char dx[5] = {0, -1, 0, 1, 0}, dy[5] = {0, 0, -1, 0, 1};
    int cur = c[f.dir] ? f.dir : 0;
    for (int i = 0; i < 5; i++) {
        if (!c[i]) continue;
        char s[8]; int ch = FACE == 1 ? kata(c[i]) : c[i];
        const char *t = s;
        switch (ch) {
            case CYCLE:   t = "変"; break;
            case DAKU:    t = "゛"; break;
            case HANDAKU: t = "゜"; break;
            case SMALL:   t = "小"; break;
            case LEFT:    t = "←"; break;
            case RIGHT:   t = "→"; break;
            case SPACE:   t = "\ue057"; break;
            default:      utf8(s, ch);
        }
        int x = cx - CW / 2 + dx[i] * CW, y = cy - CH / 2 + dy[i] * CH;
        fill_rect(x, y, CW, CH, i == cur ? &col_sel : &col_bg, 1, 1);
        fill_rect(x, y, CW, CH, &col_border, 0, 1);
        text_mid(t, x + CW / 2, y + 5, i == cur ? col_white : col_text);
    }
    return 1;
}

/* entered from the drawing function with r4 = keyboard state */
__attribute__((naked)) void hook_draw_stub(void) {
    __asm__("mov r0, r4\n bl hook_draw_popup\n cmp r0, #0\n ldrne pc, 1f\n ldrb r3, [r4, #0x1b0]\n ldr pc, 2f\n"
            "1: .word 0x070922c4\n 2: .word 0x07092b8c");
}

/* ---- menu ---- */
static void tap_name(Str *s) {
    str_make(s, options_get() & OPT_TAP ? "フリック入力: タップでも切り替え(あ→い→う)" : "フリック入力: フリックのみ");
}
static void tap_toggle(void *entry) {
    Str s;
    options_set(options_get() ^ OPT_TAP);
    tap_name(&s); str_move(entry_name(entry), &s); str_free(&s);
    tap_name(&s); toast(&s, &col_white, &col_black); str_free(&s);
}
/* after the dictionary entry was added to the settings folder: one more entry */
void hook_settings(void *folder, void *entry) {
    Str name, note;
    folder_add_entry(folder, entry);
    entry = new_(0x18);
    tap_name(&name);
    str_make(&note, "かなのキーを続けてタップしたときの動きを選びます。\n"
                    "フリックのみ: 「あ」を 2 回タップすると「ああ」\n"
                    "タップでも切り替え: 「あ」を 2 回タップすると「い」\n"
                    "(1 秒ほど待つと、同じ文字を続けて入れられます)");
    entry_make(entry, &name, 0, tap_toggle, &note);
    folder_add_entry(folder, entry);
    str_free(&note); str_free(&name);
}
/* ---- Action Replay codes from the repository: cheats/<title ID>.txt ---- */
extern void  *http_make(void *client, const Str *url);
extern void  http_header(void *client, const Str *name, const Str *value), http_timeout(void *client, int seconds);
extern int   http_get(void *client, Str *body), http_status(void *client);
extern void  http_free(void *client);
extern int   online_flag(void), online(void);
extern u64   title_id(void);
extern void  format(Str *, const char *, ...);
extern void  progress(float, const Str *title, const Str *line, const Str *, const Str *, int cancel);
extern void  box_make(void *box, const Str *title, const Str *text, int type, int);
extern int   box_show(void *box);
extern void  box_free(void *box);
extern void  file_make(void *file), file_free(void *file), file_close(void *file);
extern int   file_open(void *file, const Str *path, int mode), file_write(void *file, const void *, u32), file_flush(void *file);
extern int   file_exists(const Str *path), file_delete(const Str *path);
extern void  ar_path(Str *), ar_save(void), ar_unload(void);        /* file in use, save edits, forget (read again when opened) */
extern int   ar_backup(const Str *path), ar_replace(const Str *from, const Str *to), same_file(const Str *, const Str *);

char hook_repo[64] = "OWNER/REPO";                                  /* filled in by patch_yota.py */
static const char ar_title[] = "ARコードの取り込み";
static const char *ask_title = "確認";

static int ask(Str *text, int type) {                               /* 0 OK, 2 yes / no; frees the text */
    Str t; void *box; int r;
    str_make(&t, ask_title);
    box_make(&box, &t, text, type, 0); r = box_show(&box); box_free(&box);
    str_free(&t); str_free(text);
    return r;
}
static void say(const char *s) { Str t; str_make(&t, s); ask(&t, 0); }

static int fetch(const char *url, Str *body) {
    u64 client[64]; Str a, b; int code = 0;                         /* 0x198 bytes in the original */
    str_make(&a, url); http_make(client, &a); str_free(&a);
    str_make(&a, "User-Agent"); str_make(&b, "Mana-Plugin"); http_header(client, &a, &b); str_free(&b); str_free(&a);
    str_make(&a, "Accept"); str_make(&b, "application/vnd.github.raw+json"); http_header(client, &a, &b); str_free(&b); str_free(&a);
    http_timeout(client, 20);
    if (http_get(client, body)) code = http_status(client);
    http_free(client);
    return code;
}
static int hex(int c) { return (c >= '0' && c <= '9') || ((c | 32) >= 'a' && (c | 32) <= 'f'); }
/* removes a byte order mark and CRs; number of names, 0 if this is not a code file */
static int check_codes(Str *t) {
    const char *p = t->s, *end = p + t->len; char *q = (char *)t->s;
    if (t->len >= 3 && (u8)p[0] == 0xef && (u8)p[1] == 0xbb && (u8)p[2] == 0xbf) p += 3;
    for (; p != end; p++) { if (!*p) return 0; if (*p != '\r') *q++ = *p; }
    *q = 0; t->len = q - t->s;
    int names = 0, lines = 0;
    for (p = t->s; *p; ) {
        while (*p == ' ' || *p == '\t') p++;
        if (*p == '[' && !((p[1] == '+' && p[2] == '+') || (p[1] == '-' && p[2] == '-'))) names++;
        int i = 0;
        while (i < 17 && (i == 8 ? p[i] == ' ' : hex(p[i]))) i++;
        if (i == 17) lines++;
        while (*p && *p++ != '\n');
    }
    return lines ? names : 0;
}
static int write_file(const Str *path, const Str *text) {
    u64 file[16]; int ok = 0;                                       /* 0x50 bytes in the original */
    file_make(file);
    if (!file_open(file, path, 0x17)) {
        ok = !file_write(file, text->s, text->len);
        ok &= !file_flush(file);
        file_close(file);
    }
    file_free(file);
    if (!ok) file_delete(path);
    return ok;
}
static void install(const Str *body, int names) {
    Str path, tmp, m;
    ar_path(&path);
    if (!path.len) { str_free(&path); say("コードのファイルの場所が分かりませんでした。"); return; }
    format(&tmp, "%s.new", path.s);
    if (!write_file(&tmp, body)) say("SD カードに書き込めませんでした。\n今のコードはそのままです。");
    else {
        ar_save();
        int old = file_exists(&path) == 1;
        if (old && same_file(&path, &tmp)) { file_delete(&tmp); say("今のコードと同じです。\n取り込むものはありません。"); }
        else {
            format(&m, "GitHub のコード: %d 個\n\n%s\nに入れます。%s\n\n取り込みますか？", names, path.s,
                   old ? "\n今のコードはバックアップしてから入れ替えます。\nON にしていたコードは止まります。" : "");
            if (!ask(&m, 2)) file_delete(&tmp);
            else if (old && !ar_backup(&path)) {
                file_delete(&tmp);
                say("今のコードをバックアップできなかったので、やめました。\n今のコードはそのままです。");
            } else if (!ar_replace(&tmp, &path)) {
                file_delete(&tmp);
                say("コードを入れ替えられませんでした。");
            } else {
                ar_unload();
                format(&m, "取り込みました。(%d 個)\n\nAction Replay を開くと、新しいコードが出ます。", names);
                ask(&m, 0);
            }
        }
    }
    str_free(&tmp); str_free(&path);
}
static void import(void) {
    if (!online_flag() && !online()) { say("インターネットに接続されていません。"); return; }
    static const char *const urls[2] = {                            /* the API has no 5 minute cache, but a limit per hour */
        "https://api.github.com/repos/%s/contents/cheats/%016llX.txt",
        "https://raw.githubusercontent.com/%s/HEAD/cheats/%016llX.txt"};
    u64 id = title_id();
    Str t, l, e, body, m;
    str_make(&t, ar_title); str_make(&l, "GitHub を確認しています..."); str_make(&e, ""); str_make(&body, "");
    progress(0, &t, &l, &e, &e, 0);
    str_free(&e); str_free(&l); str_free(&t);
    int code = 0;
    for (int i = 0; i < 2 && code != 200 && code != 404; i++) {
        format(&m, urls[i], hook_repo, id);
        code = fetch(m.s, &body);
        str_free(&m);
    }
    if (code == 404) {
        format(&m, "このゲームのコードは、まだ GitHub にありません。\n\nファイル名: cheats/%016llX.txt\n(プッシュした直後は、1 分ほど待ってください)", id);
        ask(&m, 0);
    } else if (code != 200) {
        if (code) format(&m, "ダウンロードできませんでした。(HTTP %d)\n今のコードはそのままです。", code);
        else format(&m, "ダウンロードできませんでした。今のコードはそのままです。\n%s", body.s);
        ask(&m, 0);
    } else {
        int names = check_codes(&body);
        if (names) install(&body, names);
        else say("ファイルの中に Action Replay のコードがありません。\n今のコードはそのままです。");
    }
    str_free(&body);
}

void hook_import(void *entry) { ask_title = ar_title; import(); ask_title = "確認"; }

/* when the "other tools" folder is added to the menu: analysis, useful tools and string encoding
   become folders of the main menu, before it; the rest stays inside */
void hook_menu(u8 *menu, u8 *other) {
    if (!other) return;
    u8 *root = *(u8 **)(*(u8 **)(*(u8 **)(menu + 0x10) + 0x1c) + 8), *box = *(u8 **)(other + 4);
    void **a = *(void ***)(box + 0x68), **b = *(void ***)(box + 0x6c);
    if (b - a == 7) {                       /* update, settings, colours, encoding, info, useful, analysis */
        void *info = a[4];
        menu_append(root, a[6], 0);
        menu_append(root, a[5], 0);
        menu_append(root, a[3], 0);
        *(void ***)(box + 0x6c) = a + 3;
        menu_append(box, info, 0);          /* also renumbers it */
    }
    void *entry = new_(0x18);
    Str name, note;
    str_make(&name, "GitHubからARコードを取り込む");
    str_make(&note, "GitHub の cheats フォルダにある、このゲームのコード(タイトル ID.txt)をダウンロードして、今のコードと入れ替えます。\n"
                    "今のコードはバックアップします。\nインターネットにつながっている必要があります。");
    entry_make(entry, &name, 0, hook_import, &note);
    menu_append(root, *(void **)((u8 *)entry + 0x14), 0);
    str_free(&note); str_free(&name);
    menu_append(root, box, 0);
}
/* help texts, pointed to by patch_yota.py */
const char help_select[] = "SELECT : かな → カナ → 英字 → 記号 → 数字\n";
const char help_hold[]   = "フリックのキー : \ue000 を押したまま \ue006 で向きを選ぶ\n";
const char help_hold2[]  = "　(\ue000 を離すと入る、\ue001 でやめる)";
const char help_touch[]  = "かな・数字・英字 : キーを上下左右にフリック\n空白を左右にフリック : カーソル移動\n";

#include "watch.c"
#include "bp.c"
