"""Edit the menu at random, both in the plugin's memory and in the page's data, and compare the screens."""
import base64, json, os, random, subprocess, zlib
import numpy as np
from run3gx import fork

WORDS = ['移動', '無限', 'HP', 'ON', '×2.0', 'Speed', 'アイテム', '（設定）', 'ジャンプ', '・', ' ', 'gjpq', '速度を変更する', 'W', 'il', '99999', 'カメラ', '\x1b\xff\x40\x40赤\x18']


def run(c, data, at, count):
    """returns how many screens were compared; run.bad keeps those that differ"""
    result, run.bad = {}, []
    total = 0
    for wait in [fork(part, c, data, at, count, k, 4) for k in range(4)]:  # side by side
        res, bad = wait()
        run.bad += bad
        for k, v in res.items():
            s = result.setdefault(k, [0, 0, 0])
            s[0] += v[0]; s[1] += v[1]; s[2] = max(s[2], v[2])
            total += v[0]
    for k, (n, ok, worst) in result.items(): print(f'check: {k}: {ok} of {n} screens identical' + (f', worst {worst} pixels' if worst else ''))
    return dict(screens=total, same=total - len(run.bad), worst=max([b[4] for b in run.bad], default=0))


def part(c, data, at, count, number, of):
    from preview import bytes_of
    r, m, rnd = c.r, c.m, random.Random(number)
    say = lambda lo, hi: ''.join(rnd.choice(WORDS) for _ in range(rnd.randint(lo, hi)))
    flat = []
    def walk(n):
        flat.append(n)
        for k in n.get('items', ()): walk(k)
    walk(data['tree'])
    nodes = dict(zip(at, flat[1:]))
    jobs, real, what = [], [], []
    def both(kind, job, n=5):
        jobs.append(job); real.append(c.grab(job['do'] == 'bottom', n)); what.append(kind)
    put = lambda a, s: r.w32(a, m.alloc(bytes_of(s) + b'\0'), len(bytes_of(s)))

    def screen(kind, items, title, presses, main=True):
        m.show(*[a for a, _ in items])
        put(m.root + m.NAME, title)
        for _ in range(presses): r.press('DOWN', hold=2, after=2)
        sel = presses % len(items)
        its = [i for _, i in items]
        both(kind, dict(do='top', folder=dict(name=title, items=its), sel=sel, main=True))
        both(kind + '-bottom', dict(do='bottom', item=its[sel]), 1)
        for _ in range((len(items) - sel) % len(items)): r.press('DOWN', hold=1, after=2)

    # every folder as it is
    folders = [n for n in flat if n['type'] == 'folder' and n.get('items')]
    by_id = {n['id']: a for a, n in nodes.items()}
    selectable = lambda its: not any(i.get('fixed') for i in its)
    for f in folders[number::of]:
        its = [(by_id[i['id']], i) for i in f['items']]
        screen('original', its, f['name'], rnd.randrange(len(its)) if selectable(f['items']) else 0)
    # random order, names, separators
    pool = [(a, n) for a, n in nodes.items() if not n.get('fixed')]
    for _ in range(count // of):
        some = [(a, dict(n)) for a, n in rnd.sample(pool, min(len(pool), rnd.randint(1, 12)))]
        for a, n in some:
            if rnd.random() < .6: n['name'] = say(1, 9); put(a + m.NAME, n['name'])
            n['sep'] = rnd.choice((0, 0, 0, 1, 2, 5, 10, 15))
            r.wr(a + m.FLAGS, bytes([r.rd(a + m.FLAGS, 1)[0] & ~15 | n['sep']]))
        screen('edited', some, say(1, 6), rnd.randrange(len(some)))
        for a, n in some:
            put(a + m.NAME, nodes[a]['name'])
            r.wr(a + m.FLAGS, bytes([r.rd(a + m.FLAGS, 1)[0] & ~15 | nodes[a]['sep']]))
    # notes: the real ones, and random text
    if data['note']:
        noted = [n for n in flat if n['note']]
        texts = [(n['name'], n['note']) for n in sorted(noted, key=lambda n: -len(n['note']))[number:count // 4:of]]
        texts += [(say(1, 4), '\n'.join(say(1, 14) for _ in range(rnd.randint(1, 8)))) for _ in range(count // 4 // of + 1)]
        a = pool[0][0]
        m.show(a, a)
        put(m.root + m.NAME, 'note')
        for title, text in texts:
            c.set_note(bytes_of(title), bytes_of(text), a)
            c.grab()
            c.open_note()
            both('note', dict(do='note', item=dict(name=title, note=text), scroll=0,
                              folder=dict(name='note', items=[dict(pool[0][1], name=title, sep=0)] * 2)))
            r.press('B')
    js = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'check.js')
    p = subprocess.run(['node', js], input=json.dumps(dict(data=data, jobs=jobs)), capture_output=True, text=True)
    if p.returncode: raise SystemExit(p.stderr)
    result, bad = {}, []
    for i, (kind, a, line) in enumerate(zip(what, real, p.stdout.split('\n'))):
        b = np.frombuffer(zlib.decompress(base64.b64decode(line)), '<u2').reshape(a.shape)
        d = int((a != b).sum())
        s = result.setdefault(kind, [0, 0, 0])
        s[0] += 1; s[1] += d == 0; s[2] = max(s[2], d)
        if d: bad.append((kind, jobs[i], a, b, d))
    return result, bad
