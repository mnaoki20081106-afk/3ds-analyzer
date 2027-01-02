"""3gx preview: run a CTRPluginFramework plugin, cut its menu into parts, and make an editable page of it.

  python3 preview.py PLUGIN.3gx -o preview.html [--source DIR] [--title-id ID] [--font shared_font.bin] [--check]

The page holds the plugin's real frame, background, icons and font glyphs, all taken from what the plugin
itself draws; only text is put together again in the browser. --check edits the menu both ways (in the
plugin's memory and in the page's renderer) and compares every pixel.
"""
import argparse, base64, collections, json, lzma, os, random, re, struct, subprocess, sys, tempfile, zlib
import numpy as np
from run3gx import Runner, PluginError, EXE, HEAP, fork

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = 0x05000000                                                      # our own page in the plugin's address space
NOTHING = b'\x18'                                                         # "default colour" control code: draws nothing
ROWS, INFO_BUTTON = 8, (102, 42)


def text_of(b):
    """bytes -> str; the 3 colour bytes after ESC become one character each"""
    out, i = '', 0
    for m in re.finditer(rb'\x1b(...)|\x11(..)', b, re.S):
        out += b[i:m.start()].decode('utf-8', 'replace') + chr(m[0][0]) + ''.join(map(chr, m[0][1:]))
        i = m.end()
    return out + b[i:].decode('utf-8', 'replace')


def bytes_of(s):
    out, i = b'', 0
    for m in re.finditer(r'\x1b(...)|\x11(..)', s, re.S):
        out += s[i:m.start()].encode() + bytes(map(ord, m[0]))
        i = m.end()
    return out + s[i:].encode()


class Menu:
    """the menu objects in the plugin's memory (MenuItem, MenuFolderImpl, MenuEntryImpl of CTRPF 0.5 - 0.8)"""
    NAME, FIRST, NOTE, FLAGS, TYPE, CONTAINER, ITEMS = 4, 28, 52, 80, 81, 84, 104
    GAME, FUNC, FULL, EFLAGS, HOTKEYS = 92, 96, 100, 124, 132

    def __init__(self, r):
        self.r, self.free = r, SCRATCH
        r.map(SCRATCH, 0x100000)
        self.nothing = self.alloc(NOTHING + b'\0')

    def alloc(self, b):
        if self.free + len(b) > SCRATCH + 0xFF000: self.free = SCRATCH + 16
        at = self.free
        self.r.wr(at, b)
        self.free = at + len(b) + 3 & ~3
        return at

    def string(self, at): return self.r.rd(self.r.r32(at), self.r.r32(at + 4))

    def set_string(self, at, b):
        self.r.w32(at, self.alloc(b + b'\0'), len(b))

    def find(self):
        r = self.r
        w = np.frombuffer(r.rd(HEAP, r.heap_size), '<u4')
        n = len(w) - 40
        ok = (w[:n] >= EXE) & (w[:n] < EXE + r.exe_size) & ((w[20:n + 20] >> 8 & 0xFF) <= 1)
        for k in (1, 7, 13):
            at = HEAP + 4 * (np.arange(n) + k + 2)
            p, size = w[k:n + k], w[k + 1:n + k + 1]
            ok &= (size < 0x4000) & (((p == at) & (size < 16)) | ((p >= HEAP) & (p < HEAP + r.heap_size)))
        items = {HEAP + 4 * int(i) for i in np.nonzero(ok)[0]}
        folders = {}
        for f in items:
            if r.rd(f + self.TYPE, 1)[0]: continue
            b, e = r.r32(f + self.ITEMS), r.r32(f + self.ITEMS + 4)
            if not (HEAP <= b < e < HEAP + r.heap_size and (e - b) % 4 == 0 and e - b < 0x4000): continue
            kids = struct.unpack(f'<{(e - b) // 4}I', r.rd(b, e - b))
            if all(k in items for k in kids): folders[f] = kids
        def count(f, seen=()):
            return 0 if f in seen else sum(1 + count(k, (*seen, f)) for k in folders.get(f, ()) if r.r32(k + self.CONTAINER) == f)
        roots = [f for f in folders if r.r32(f + self.CONTAINER) == 0]
        if not roots: raise PluginError('no CTRPluginFramework menu was found in memory')
        self.root, self.folders = max(roots, key=count), folders
        return self.root

    def tree(self, at=None, path=()):
        r, at = self.r, at or self.root
        node = dict(at=at, name=text_of(self.string(at + self.NAME)), note=text_of(self.string(at + self.NOTE)),
                    sep=r.rd(at + self.FLAGS, 1)[0] & 15)
        if r.rd(at + self.TYPE, 1)[0] == 0:
            node['type'] = 'folder'
            node['items'] = [self.tree(k, (*path, at)) for k in self.folders.get(at, ()) if k not in path]
        else:
            game, func, fl = r.r32(at + self.GAME), r.r32(at + self.FUNC), r.rd(at + self.EFLAGS, 1)[0]
            node['type'] = 'check' if game else 'gear' if func and not fl & 8 else 'text'
            if game and func: node['gear'] = 1
            if fl & 8: node['fixed'] = 1                                  # cannot be selected
            if fl & 1: node['on'] = 1
        return node

    def add_keys(self, nodes):
        """n['keys'] = what the plugin itself puts after the note of an entry with hotkeys (GetNote: "Hotkeys:" ...)"""
        r, old = self.r, self.r.rd(self.root + self.ITEMS, 12)
        for n in nodes:
            h = r.r32(n['at'] + self.HOTKEYS)
            if n['type'] == 'folder' or not HEAP <= h < HEAP + r.heap_size: continue
            if r.r32(h) == h and r.r32(h + 8) == r.r32(h + 12): continue  # HotkeyManager {owner, callback, vector}: empty, nothing to draw
            self.show(n['at'])
            r.frames(4)
            p, size = r.r32(n['at'] + self.FULL), r.r32(n['at'] + self.FULL + 4)
            if not (HEAP <= p < HEAP + r.heap_size and size < 0x4000): continue
            full = text_of(r.rd(p, size))
            if full.startswith(n['note']) and len(full) > len(n['note']): n['keys'] = full[len(n['note']):]
        r.wr(self.root + self.ITEMS, old)
        r.frames(4)

    def show(self, *items):
        """make the root folder show these items (addresses)"""
        at = self.alloc(struct.pack(f'<{len(items)}I', *items))
        self.r.w32(self.root + self.ITEMS, at, at + 4 * len(items), at + 4 * len(items))


def fit_color(before, after, draw):
    """the 8-bit colour that turns `before` into `after`: the screen keeps only 5 or 6 bits of it"""
    out = []
    for shift, bits in ((11, 5), (5, 6), (0, 5)):
        lo, mask = 8 - bits, (1 << bits) - 1
        a, b = (before >> shift & mask).astype(np.float32) * (1 << lo), after >> shift & mask
        best = min(range(256), key=lambda c: (int(np.count_nonzero(draw(a, c).astype(int) >> lo != b)), abs(c - 255) if c > 247 else 0))
        out.append(best)
    return out


class Cutter:
    def __init__(self, a):
        self.a = a
        if a.font: self.font = open(a.font, 'rb').read()
        else: self.font = lzma.open(os.path.join(HERE, 'font.bcfnt.xz')).read()
        self.r, self.m = self.start()

    def start(self):
        a = self.a
        sd = tempfile.mkdtemp(prefix='sd3gx')
        r = Runner(a.plugin, self.font, sd, a.title_id, a.verbose)
        folder = os.path.join(sd, 'luma', 'plugins', f'{r.tid64:016X}')
        os.makedirs(folder)
        r.plugin_path = f'/luma/plugins/{r.tid64:016X}/plugin.3gx'
        with open(os.path.join(folder, 'plugin.3gx'), 'wb') as f: f.write(r.file)
        r.frames(60 * 7)
        before = r.screen(1)
        for _ in range(4):
            r.press(*a.open.split('+'), after=40)
            if (r.screen(1) != before).any(): break
        else: raise PluginError('the menu did not open (use --open KEY for other hotkeys)')
        m = Menu(r)
        m.find()
        r.frozen = r.now
        return r, m

    def grab(self, bottom=False, n=4):
        self.r.frames(n)
        return self.r.screen(bottom).copy()

    def cut(self):
        r, m = self.r, self.m
        self.original = self.grab(), self.grab(True, 1)
        tree = m.tree()
        def walk(n):
            yield n
            for k in n.get('items', ()): yield from walk(k)
        nodes = list(walk(tree))[1:]
        m.add_keys(nodes)
        keyed = [(n['at'], r.r32(n['at'] + m.HOTKEYS)) for n in nodes if 'keys' in n]
        for at, _ in keyed: r.w32(at + m.HOTKEYS, 0)                             # until the end: plain notes only
        used = {ord(c) for n in (tree, *nodes) for c in n['name'] + n['note'] + n.get('keys', '')}
        glyphs = fork(self.harvest, used)
        out = dict(info=r.info, tid=f'{r.tid64:016X}', tree=tree, title=dict(), row=dict())
        img = self.images = []
        def keep(a):
            for i, b in enumerate(img):
                if a.shape == b.shape and (a == b).all(): return i
            img.append(a)
            return len(img) - 1

        for n in nodes:
            n['old'] = r.rd(n['at'] + m.NAME, 8), r.rd(n['at'] + m.FIRST, 8), r.rd(n['at'] + m.NOTE, 8)
            r.w32(n['at'] + m.NAME, m.nothing, 1)
        flags = {n['at']: r.rd(n['at'] + m.FLAGS, 1)[0] for n in nodes}
        for n in nodes: r.wr(n['at'] + m.FLAGS, bytes([flags[n['at']] & ~0x2F]))
        title = m.string(m.root + m.NAME)

        # ---- the frame, and the title of the main menu and of a folder
        r.w32(m.root + m.NAME, m.nothing, 1)
        m.show()
        plate = self.grab()
        entry = next((n for n in nodes if n['type'] != 'folder'), None)      # replaced below by a more typical one
        folder = next((n for n in nodes if n['type'] == 'folder'), None)

        # ---- the look of every item (icon) and the buttons that go with it, once without and once with a note
        def look(at):
            if at in dict(keyed): r.w32(at + m.HOTKEYS, dict(keyed)[at])  # its button
            m.show(at)
            old = m.r.rd(at + m.NOTE, 8)
            m.r.w32(at + m.NOTE, m.nothing, 0)
            a, b = self.grab(), r.screen(1)
            m.r.w32(at + m.NOTE, m.nothing, 1)
            c = self.grab(True)
            m.r.wr(at + m.NOTE, old)
            if at in dict(keyed): r.w32(at + m.HOTKEYS, 0)
            return a, b, c
        looks, reps, tops = {}, [], []
        def add(node, shots=None):
            a, b0, b1 = shots or look(node['at'])
            b0, b1 = keep(b0), keep(b1)
            i = next((i for i, t in enumerate(tops) if (t == a).all()), None)
            if i is None:
                i = len(tops)
                tops.append(a)
                reps.append((node['at'], r.rd(node['at'] + m.GAME, 8), r.rd(node['at'] + m.EFLAGS, 1)))
            return dict(icon=i, bottom=[b0, b1])
        cpus = min(4, os.cpu_count() or 1)
        def unique(part):
            seen, out = {}, []
            for n in part:
                shots = look(n['at'])
                k = tuple(s.tobytes() for s in shots)
                out.append(seen.setdefault(k, shots))
            return out
        size = -(-len(nodes) // cpus)
        jobs = [fork(unique, nodes[i:i + size]) for i in range(0, len(nodes), size)]
        shots = [s for j in jobs for s in j()]
        for n, s in zip(nodes, shots): n.update(add(n, s))
        kinds = {}
        if folder: kinds['folder'] = add(folder)
        if entry:
            plain = [n for n in nodes if n['type'] == 'check' and not n.get('gear')] or [entry]
            common = collections.Counter(tuple(n['bottom']) for n in plain).most_common(1)[0][0]
            entry = next(n for n in plain if tuple(n['bottom']) == common)
            at = entry['at']
            old, fl = r.rd(at + m.GAME, 8), r.rd(at + m.EFLAGS, 1)
            for name, g, f, e in (('check', 1, 0, 0), ('on', 1, 0, 1), ('gear', 0, 1, 0), ('text', 0, 0, 0)):
                r.w32(at + m.GAME, g and EXE + 0x100, f and EXE + 0x100)
                r.wr(at + m.EFLAGS, bytes([e]))
                kinds[name] = add(entry)
            r.wr(at + m.GAME, old); r.wr(at + m.EFLAGS, fl)
        out['kinds'] = kinds
        if 'folder' not in kinds: kinds['folder'] = kinds['text']

        # ---- rows: each look on each line, selected or not
        at0, g0, f0 = reps[kinds['folder']['icon']]
        sel = []
        m.show(*[at0] * ROWS)
        for k in range(ROWS - 1):
            sel.append(self.grab())
            r.press('DOWN', hold=2, after=2)
        r.press('DOWN', hold=2, after=2)                                  # from the last item to the first
        ys = [np.nonzero((sel[k] != sel[k + 1]).any(1))[0] for k in range(2)]
        y0, pitch = int(ys[0][0]), int(ys[1][0] - ys[0][0])
        out['row'] = dict(y=y0, pitch=pitch)
        if not 10 <= pitch <= 40: raise PluginError(f'unexpected menu layout (row height {pitch})')
        strips = []
        for i, (at, g, f) in enumerate(reps):
            old = r.rd(at + m.GAME, 8), r.rd(at + m.EFLAGS, 1)
            r.wr(at + m.GAME, g); r.wr(at + m.EFLAGS, f)
            shots = []
            m.show(*[at] * ROWS)
            for k in range(ROWS - 1):
                shots.append(self.grab(n=3))
                r.press('DOWN', hold=2, after=2)
            r.press('DOWN', hold=2, after=2)
            r.wr(at + m.GAME, old[0]); r.wr(at + m.EFLAGS, old[1])
            cut = lambda s, k: keep(s[y0 + k * pitch:y0 + (k + 1) * pitch])
            fixed = f[0] & 8
            strips.append([[cut(shots[1 if k == 0 else 0], k) for k in range(ROWS)],
                           [cut(shots[min(k, ROWS - 2)], k) for k in range(ROWS)]])
        out['strips'] = strips
        self.kinds, self.keep, self.plate = kinds, keep, plate
        self.glyph = glyphs = glyphs()
        keys = sorted(glyphs)
        out['glyphs'] = dict(codes=keys, x=[glyphs[c][0] for c in keys], a=[glyphs[c][1] for c in keys])

        # ---- text: position, colours, limits
        name = 'Wあ漢g字%'
        def ink(g, a, c):                                                 # one glyph blended onto a (float) background
            al = g.astype(np.float32) / np.float32(255)
            return np.where(g > 12, al * np.float32(c) + a * (np.float32(1) - al), a)
        def measure(before, after, s, lo, hi):
            """where the text starts and its colour, looking only at lines lo..hi"""
            G = [self.glyph[ord(ch)] for ch in s]
            best = None
            for gw in (13, 14):
                width = max(sum(int(x + a) for x, a, _ in G) + 16, 40)
                al = np.zeros((16, width), np.uint8)
                x = 0
                for xo, xa, d in G:
                    x += int(xo)
                    g = d[:16 * gw].reshape(16, gw)
                    if x + gw <= width: al[:, x:x + gw] = np.maximum(al[:, x:x + gw], g)
                    x = int(x + xa)
                changed = np.argwhere(before[lo:hi] != after[lo:hi])
                if not len(changed): continue
                cy, cx = changed.min(0); cy += lo
                iy, ix = np.argwhere(al > 60).min(0)
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        y, x = int(cy - iy + dy), int(cx - ix + dx)
                        if y < 0 or x < 0 or y + 16 > 240 or x + width > 400: continue
                        a, b = before[y:y + 16, x:x + width], after[y:y + 16, x:x + width]
                        solid = al == 255
                        if solid.any() and len(np.unique(b[solid])) > 1: continue
                        inside = ((a != b) & (al <= 12)).sum()
                        if best is None or inside < best[0]: best = inside, x, y, gw, al, a, b
            if best is None: raise PluginError('could not find the text on the screen')
            _, x, y, gw, al, a, b = best
            return dict(x=x, y=y, color=fit_color(a, b, lambda p, c: ink(al, p, c))), gw
        m.show(at0, at0)
        base = self.grab()
        r.wr(at0 + m.FLAGS, bytes([r.rd(at0 + m.FLAGS, 1)[0] | 1]))       # a line in front of the item, under the cursor
        lined = self.grab()
        r.wr(at0 + m.FLAGS, bytes([r.rd(at0 + m.FLAGS, 1)[0] & ~1]))
        d = np.argwhere(lined[y0:y0 + pitch] != base[y0:y0 + pitch])
        out['row']['over'] = int(lined[y0 + d[0][0], d[0][1]]) if len(d) else None
        r.w32(at0 + m.NAME, m.alloc(name.encode() + b'\0'), len(name.encode()))
        shot = self.grab()
        s, gw = measure(base, shot, name, y0, y0 + pitch)
        u, _ = measure(base, shot, name, y0 + pitch, y0 + 2 * pitch)
        out['row'].update(x=s['x'], ty=s['y'] - y0, sel=s['color'], unsel=u['color'], limit=0)
        out['gw'] = gw
        out['text'] = None
        def limit(put, x, lo, hi):
            """the x that no glyph may cross: the largest end of a text that was still drawn whole"""
            end = x
            for lead in ('', 'i', 'l', 'n', 'あ', 'a', 'ii', 'W', 'm', 'il', 't', 'v'):
                for ch in 'il':
                    t = lead + ch * 150
                    put(t)
                    shot = self.grab(n=3)
                    green = lambda s: (s[lo:hi] >> 5 & 63).astype(int)
                    cols = np.nonzero((abs(green(shot) - green(self.blank)) > 20).any(0))[0]
                    if not len(cols): continue
                    w, best = x, None
                    for c in t:
                        xo, xa, d = self.glyph[ord(c)]
                        ink = np.nonzero((d[:16 * gw].reshape(16, gw) > 128).any(0))[0]
                        last = int(w + xo + ink.max())
                        w = int(w + xo + xa)
                        if best is None or abs(last - cols[-1]) < best[0]: best = abs(last - cols[-1]), w
                    end = max(end, best[1])
            return end
        self.blank = base
        def put_row(t): r.w32(at0 + m.NAME, m.alloc(t.encode() + b'\0'), len(t))
        m.show(at0, at0)
        put_row(NOTHING.decode()); self.blank = self.grab()
        out['row']['limit'] = limit(put_row, s['x'], y0 + pitch, y0 + 2 * pitch)
        put_row(NOTHING.decode())

        def titled(where, plate):
            # the line below grows with the text
            self.blank = plate
            top = np.nonzero((plate != self.plate).any(1))[0]
            def put(t): r.w32(where + m.NAME, m.alloc(t.encode() + b'\0'), len(t.encode()))
            put(name)
            shot = self.grab()
            full = np.nonzero((shot != plate).sum(1) > 0)[0]
            t, _ = measure(plate, shot, name, max(0, y0 - 30), y0)
            text = self.width(name)
            line = None
            for y in range(t['y'] + 14, y0):
                d = np.nonzero(shot[y] != plate[y])[0]
                if len(d) == text and d[-1] - d[0] == text - 1: line = dict(x=int(d[0]), y=y, color=int(shot[y, d[0]]))
            t.update(line=line, plate=keep(plate))
            t['limit'] = limit(put, t['x'], t['y'], min(t['y'] + 15, y0))
            put(NOTHING.decode())
            return t
        both = '\x18' + name                                              # code 18: the main text colour
        r.w32(at0 + m.NAME, m.alloc(both.encode() + b'\0'), len(both.encode()))
        out['text'] = measure(self.blank, self.grab(), name, y0 + pitch, y0 + 2 * pitch)[0]['color']
        put_row(NOTHING.decode())
        m.show()
        out['main'] = titled(m.root, self.grab())
        out['sub'] = out['main']
        if folder:
            at = folder['at']
            old = r.rd(at + m.ITEMS, 12)
            m.show(at)
            self.r.frames(3)
            r.press('A')
            x = m.alloc(b'\0' * 4)
            r.w32(at + m.ITEMS, x, x, x)
            out['sub'] = titled(at, self.grab())
            r.wr(at + m.ITEMS, old)
            r.press('B')

        # ---- the note window
        out['note'] = None
        def note(title, text, at=at0):
            for o, b in ((m.NAME, title), (m.FIRST, title), (m.NOTE, text)): r.w32(at + o, m.alloc(b + b'\0'), len(b))
            r.wr(at + m.FLAGS, bytes([r.rd(at + m.FLAGS, 1)[0] | 0x40]))  # "the note changed"
            r.frames(3)
        self.set_note = note
        note(NOTHING, NOTHING)
        def shown(title):                                                 # the menu behind the window, and the window
            note(title, NOTHING)
            behind = self.grab()
            window = self.open_note()
            r.press('B')
            return behind, window
        m.show(at0, at0)
        closed, opened = shown(NOTHING)
        if (opened != closed).any():
            m.show(*[at0] * ROWS)
            r.w32(at0 + m.NAME, m.alloc(('漢' * 21).encode() + b'\0'), 63)
            behind = self.grab()
            window = self.open_note()                                     # the window hides the text: that shows its size
            r.press('B')
            m.show(at0, at0)
            d = np.argwhere((opened != closed) | (window != behind))
            (t, l), (b, rr) = d.min(0), d.max(0)
            box = [int(l), int(t), int(rr - l + 1), int(b - t + 1)]
            p = dict(box=box, plate=keep(opened[t:b + 1, l:rr + 1]), line=None)
            note(name.encode(), name.encode())
            shot = self.open_note()
            r.press('B')
            tt, _ = measure(opened, shot, name, t, t + 26)
            body, _ = measure(opened, shot, name, t + 26, t + 60)
            right = l + 5 + box[2] - 10                                   # TextBox::Draw
            tt['limit'] = body['limit'] = int(right)
            p.update(title=tt, text=body)
            for y in range(tt['y'] + 14, body['y'] + 1):
                d = np.nonzero(shot[y] != opened[y])[0]
                if len(d) == self.width(name): p['line'] = dict(x=int(d[0]), y=y, color=int(shot[y, d[0]]), max=int(right - d[0]))
            out['note'] = p
        note(NOTHING, NOTHING)
        r.w32(at0 + m.NAME, m.nothing, 1)
        for n in nodes:
            r.wr(n['at'] + m.FLAGS, bytes([flags[n['at']]]))
            for o, b in zip((m.NAME, m.FIRST, m.NOTE), n.pop('old')): r.wr(n['at'] + o, b)
        for at, v in keyed: r.w32(at + m.HOTKEYS, v)
        r.w32(m.root + m.NAME, m.alloc(title + b'\0'), len(title))
        self.out, self.nodes = out, nodes
        return out

    def open_note(self):
        self.r.skip(.6)                                                   # a button rests for half a second after use
        self.r.tap(*INFO_BUTTON)
        return self.grab()

    def width(self, s):
        w = 0
        for c in s: w = int(w + sum(self.glyph[ord(c)][:2]))
        return w

    # ---- glyphs, as the plugin itself shrinks them
    def codes(self, used):
        f = self.r.font
        g = lambda o: struct.unpack_from('<I', f, o)[0]
        have, o = set(), 0x80 + 0x14
        for _ in range(g(0x90)):
            if f[o:o + 4] == b'CMAP':
                lo, hi, how = struct.unpack_from('<3H', f, o + 8)
                if how == 0: have.update(range(lo, hi + 1))
                elif how == 1: have.update(lo + i for i in range(hi - lo + 1) if struct.unpack_from('<H', f, o + 20 + 2 * i)[0] != 0xFFFF)
                else: have.update(struct.unpack_from('<H', f, o + 22 + 4 * i)[0] for i in range(struct.unpack_from('<H', f, o + 20)[0]))
            o += g(o + 4)
        first = used | set(range(0x20, 0x7F)) | {ord(c) for c in 'あ漢字'}
        def rank(c):
            if c in first: return 0
            if 0x3000 <= c < 0x3100 or 0xFF00 <= c or 0x2000 <= c < 0x2700 or c < 0x500: return 1
            try: return 2 if '亜'.encode('euc_jp') <= chr(c).encode('euc_jp') <= '腕'.encode('euc_jp') else 3
            except UnicodeEncodeError: return 4
        return sorted((c for c in have if c >= 0x20 and c != 0x7F and not 0xD800 <= c < 0xE000), key=lambda c: (rank(c), c))

    def index(self, code):
        f = self.r.font
        o = 0x80 + 0x14
        for _ in range(struct.unpack_from('<I', f, 0x90)[0]):
            if f[o:o + 4] == b'CMAP':
                lo, hi, how = struct.unpack_from('<3H', f, o + 8)
                if lo <= code <= hi:
                    if how == 0: return struct.unpack_from('<H', f, o + 20)[0] + code - lo
                    if how == 1: v = struct.unpack_from('<H', f, o + 20 + 2 * (code - lo))[0]
                    else:
                        n = struct.unpack_from('<H', f, o + 20)[0]
                        v = dict(struct.unpack_from('<2H', f, o + 22 + 4 * i) for i in range(n)).get(code, 0xFFFF)
                    if v != 0xFFFF: return v
            o += struct.unpack_from('<I', f, o + 4)[0]
        return struct.unpack_from('<H', f, 0x80 + 0x14 + 0xA)[0]

    def harvest(self, used):
        """have the plugin measure a name that holds the characters, then read its glyph cache"""
        r, m = self.r, self.m                                             # (runs in a copy: it may run out of memory)
        codes = self.codes(used)
        unknown = next(c for c in range(0x0E01, 0xFFFF) if c not in set(codes))
        codes.insert(0, unknown)                                          # drawn as the font's "no such character"
        at = m.folders[m.root][0]
        m.show(at, at)
        done, full, self.glyph = 0, False, {}
        cache = {}
        while done < len(codes) and not full:
            part = codes[done:done + 600]
            text = ''.join(map(chr, part)).encode()
            r.w32(at + m.NAME, m.alloc(text + b'\0'), len(text))
            for _ in range(6):                                            # a key can get lost while the plugin is busy
                try: r.press('DOWN', hold=2, after=2)
                except PluginError: full = True; break                        # out of memory: the rest is rare kanji
                heap = r.rd(HEAP, r.heap_size)
                w = np.frombuffer(heap, '<u4')
                fl = np.frombuffer(heap, '<f4')
                inside = lambda v: (v >= HEAP) & (v < HEAP + r.heap_size - 256) & (v % 4 == 0)
                node, key, val = w[:-2], w[1:-1], w[2:]                       # unordered_map node: next, key, value
                for i in np.nonzero(((node == 0) | inside(node)) & (key < 0x8000) & inside(val))[0]:
                    k = int(key[i])
                    if k in cache or int(w[i - 1]) & ~3 not in (0x10, 0x18): continue
                    g = int(val[i]) - HEAP >> 2
                    x, a, p = float(fl[g]), float(fl[g + 1]), int(w[g + 2])
                    if int(w[g - 1]) & ~3 not in (0x10, 0x18): continue            # malloc's block sizes: a Glyph ...
                    if -8 <= x <= 16 and 0 <= a <= 20 and x == round(x) and p % 4 == 0 and HEAP <= p < HEAP + r.heap_size - 224:
                        if int(w[(p - HEAP >> 2) - 1]) & ~3 not in (0xE8, 0xF0): continue        # ... and its 14x16 picture
                        if x or a: cache[k] = x, a, np.frombuffer(heap, np.uint8, 224, p - HEAP)
                g = np.arange(len(w) - 62)                                    # template/ctrpf FastDraw.cpp: Glyph, index, next, picture in one block
                for i in np.nonzero((w[2:len(w) - 60] == HEAP + 4 * g + 20) & (w[3:len(w) - 59] < 0x8000))[0]:
                    x, a, k = float(fl[i]), float(fl[i + 1]), int(w[i + 3])
                    if k not in cache and -8 <= x <= 16 and 0 <= a <= 20 and x == round(x) and (x or a):
                        cache[k] = x, a, np.frombuffer(heap, np.uint8, 224, 4 * int(i) + 20)
                if all(self.index(c) in cache for c in part): break
            done += len(part)
            for c in part:
                i = self.index(c)
                if i in cache: self.glyph[c] = cache[i]
        self.glyph[0xFFFF] = self.glyph.pop(unknown, None) or self.glyph.get(ord('?'))
        missing = [c for c in codes[1:300] if c not in self.glyph]
        if missing: raise PluginError('the letters were not found in memory: this plugin was built with a changed '
                                      f'CTRPluginFramework font cache ({len(missing)} missing)')
        if self.a.verbose: print(len(self.glyph), 'of', len(codes), 'glyphs', file=sys.stderr)
        return self.glyph


def pack(b): return base64.b64encode(zlib.compress(b, 9)).decode()


def finish(c, a):
    """the data the page needs"""
    out = c.out
    keys = out['glyphs']['codes']
    al = np.stack([c.glyph[k][2] for k in keys])
    out['glyphs'] = dict(codes=pack(np.array(keys, '<u2').tobytes()), x=pack(np.array(out['glyphs']['x'], 'i1').tobytes()),
                         a=pack(np.array(out['glyphs']['a'], '<f4').tobytes()), data=pack(al.T.tobytes()), n=len(keys))
    out['images'] = [[*i.shape[::-1]] for i in c.images]
    out['pixels'] = pack(b''.join(i.astype('<u2').tobytes() for i in c.images))
    ids = 0
    def clean(n):
        nonlocal ids
        n['id'] = ids = ids + 1
        n.pop('at')
        for k in n.get('items', ()): clean(k)
    clean(out['tree'])
    remote = lambda d: re.search(r'([^/:]+/[^/]+?)(\.git)?$', subprocess.run(
        ['git', '-C', d, 'remote', 'get-url', 'origin'], capture_output=True, text=True).stdout.strip())
    tool = remote(HERE)
    out['tool'] = tool and f'https://github.com/{tool[1]} の tools/preview/README.md'
    out['repo'], out['file'] = a.repo or '', os.path.basename(a.plugin)
    if a.source:
        git = lambda *x: subprocess.run(['git', '-C', a.source, *x], capture_output=True, text=True).stdout.strip()
        if not a.repo:
            m = remote(a.source)
            out['repo'] = m[1] if m else ''
        out['commit'] = git('rev-parse', '--short', 'HEAD')
        where = {}
        for d, sub, files in os.walk(a.source):
            sub[:] = [s for s in sub if not s.startswith('.') and s not in ('build', 'dist', 'node_modules')]
            for f in files:
                if not f.endswith(('.cpp', '.hpp', '.c', '.h', '.cc')): continue
                p = os.path.join(d, f)
                for i, line in enumerate(open(p, encoding='utf-8', errors='replace'), 1):
                    if line.lstrip().startswith('//'): continue
                    for s in re.findall(r'"((?:[^"\\]|\\.)+)"', line):
                        where.setdefault(s, []).append(f'{os.path.relpath(p, a.source)}:{i}')
        def mark(n):
            shown = re.sub(r'\x1b...|\x18', '', n['name'], flags=re.S)
            w = where.get(shown) or where.get(re.sub(r' ?[(（][^()（）]*[)）]$', '', shown))
            if w: n['src'] = list(dict.fromkeys(w))[:3]
            for k in n.get('items', ()): mark(k)
        mark(out['tree'])
    return out


def write_png(path, px):
    h, w = px.shape
    rgb = np.stack([(px >> 11) * 255 // 31, (px >> 5 & 63) * 255 // 63, (px & 31) * 255 // 31], 2).astype(np.uint8)
    raw = np.concatenate([np.zeros((h, 1), np.uint8), rgb.reshape(h, -1)], 1).tobytes()
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('plugin'); p.add_argument('-o', '--output', default='preview.html')
    p.add_argument('--source', help='source folder of the plugin: edits then name the file and line')
    p.add_argument('--repo', help='owner/name shown in the instructions (default: from --source)')
    p.add_argument('--title-id', type=lambda s: int(s, 16), default=0, help='needed when the plugin tests the title ID')
    p.add_argument('--font', help="shared_font.bin dumped from your 3DS: exactly the console's letters")
    p.add_argument('--open', default='SELECT', help='keys that open the menu, e.g. L+DOWN')
    p.add_argument('--png', help='also save the real first screen here')
    p.add_argument('--check', type=int, nargs='?', const=40, default=0, metavar='N', help='compare N random edits, pixel by pixel')
    p.add_argument('--list', action='store_true', help='only print the menu as text, to diff two builds (no page)')
    p.add_argument('-v', '--verbose', action='store_true')
    a = p.parse_args()
    try:
        c = Cutter(a)
        if a.list:
            tree, todo = c.m.tree(), []
            def walk(n):
                for k in n.get('items', ()): todo.append(k); walk(k)
            walk(tree)
            c.m.add_keys(todo)
            def show(n, path):
                for k in n.get('items', ()):
                    name = re.sub(r'\x1b...|\x18', '', k['name'], flags=re.S)
                    print(f'{path}{name}  [{k["type"]}{"+gear" if k.get("gear") else ""}]')
                    text = k['note'] + k.get('keys', '')
                    if text: print('    ' + re.sub(r'\x1b...|\x18', '', text, flags=re.S).rstrip().replace('\n', '\n    '))
                    show(k, path + name + ' > ')
            return show(tree, '')
        c.cut()
        if a.png:
            both = np.zeros((480, 400), np.uint16)
            both[:240], both[240:, 40:360] = c.original
            write_png(a.png, both)
        tree_at = [n['at'] for n in c.nodes]
        data = finish(c, a)
        data['ownFont'] = bool(a.font)
    except PluginError as e: sys.exit(f'preview: {e}')
    if a.check:
        import check
        print('checking...', flush=True)
        data['checked'] = check.run(c, data, tree_at, a.check)
    text = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    page = open(os.path.join(HERE, 'page.html'), encoding='utf-8').read()
    page = page.replace('/*RENDER*/', open(os.path.join(HERE, 'render.js'), encoding='utf-8').read()).replace('/*DATA*/', text)
    with open(a.output, 'w', encoding='utf-8') as f: f.write(page)
    print(f'{a.output}: {len(c.nodes)} items, {data["glyphs"]["n"]} characters, {len(page) >> 10} KiB')


if __name__ == '__main__': main()
