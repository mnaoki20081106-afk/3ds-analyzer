// Puts a menu screen together from the parts that preview.py cut out of the plugin's own pictures.
// Text follows CTRPluginFramework's Renderer::DrawSysString, DrawGlyph and TextBox, step by step:
// a pixel must come out as the plugin would have written it (RGB565, truncated, single precision).
function makeRenderer(D, inflate) {
  const f = Math.fround;
  const bytes = async s => new Uint8Array(await inflate(Uint8Array.from(atob(s), c => c.charCodeAt(0))));
  const R = {};
  let glyphs, images = [], GW = D.gw, N;

  R.load = async () => {
    const [codes, xo, xa, data, px] = await Promise.all(
      [D.glyphs.codes, D.glyphs.x, D.glyphs.a, D.glyphs.data, D.pixels].map(bytes));
    const code = new Uint16Array(codes.buffer), ox = new Int8Array(xo.buffer), ax = new Float32Array(xa.buffer);
    N = code.length;
    glyphs = new Map();
    code.forEach((c, i) => glyphs.set(c, { x: ox[i], a: ax[i], w: ox[i] + ax[i], i }));
    R.data = data;
    const all = new Uint16Array(px.buffer);
    let at = 0;
    for (const [w, h] of D.images) { images.push({ w, h, px: all.subarray(at, at + w * h) }); at += w * h; }
  };
  R.has = c => glyphs.has(c.codePointAt(0));
  R.image = i => images[i];
  const glyph = c => glyphs.get(c.codePointAt(0)) || glyphs.get(0xFFFF);

  // text -> characters and colour changes; control codes as in CTRPF: 1B r g b, 18, 11 lo hi
  function* parts(s) {
    s = s.replace(/^\uFEFF/, '');
    for (let i = 0; i < s.length;) {
      const c = s.charCodeAt(i);
      if (c === 0x1B) { yield { color: [1, 2, 3].map(k => s.charCodeAt(i + k) & 255) }; i += 4; }
      else if (c === 0x18) { yield { color: 0 }; i++; }
      else if (c === 0x11) { yield { skip: s.charCodeAt(i + 1) & 255 | (s.charCodeAt(i + 2) & 255) << 8 }; i += 3; }
      else if (c === 10 || c === 13) { yield { nl: c }; i++; }
      else { const ch = String.fromCodePoint(s.codePointAt(i)); yield { ch }; i += ch.length; }
    }
  }
  R.width = s => {
    let w = 0;
    for (const p of parts(s)) if (p.ch) w += glyph(p.ch).w;
      else if (p.skip & 0x8000) w = Math.max(w, p.skip & 0x1FF);
    return w;
  };
  R.plain = s => { let o = ''; for (const p of parts(s)) if (p.ch) o += p.ch; else if (p.nl === 10) o += '\n'; return o; };

  const blend = (px, at, c, alpha) => {
    const v = px[at], a = f(alpha / 255), m = f(1 - a);
    const mix = (fg, bg) => Math.min(255, Math.trunc(f(f(a * fg) + f(bg * m))));
    px[at] = mix(c[0], v >> 8 & 0xF8) >> 3 << 11 | mix(c[1], v >> 3 & 0xFC) >> 2 << 5 | mix(c[2], v << 3 & 0xF8) >> 3;
  };
  const line = (S, x, y, w, c, dotted) => {
    for (let i = 0; i < w; i++) if (x + i >= 0 && x + i < S.w && y >= 0 && y < S.h && !(dotted && i % 10 > 4)) S.px[y * S.w + x + i] = c;
  };
  const c565 = c => c[0] >> 3 << 11 | c[1] >> 2 << 5 | c[2] >> 3;

  // DrawSysString: returns the x where the text ends; state.color survives colour codes (note window)
  R.text = (S, s, x, y, limit, color, offset = 0, state = {}) => {
    let c = color;
    for (const p of parts(s)) {
      if (x >= limit) break;
      if ('color' in p) { c = p.color || D.text; state.color = c; continue; }
      if (p.nl) continue;
      if (p.skip !== undefined) { const to = p.skip & 0x1FF; if (p.skip & 0x8000 && to > x && to < limit) x = to; continue; }
      const g = glyph(p.ch);
      if (x + g.w > limit) break;
      if (offset >= g.w) { offset = f(offset - g.w); continue; }
      x += g.x;
      let row = 0, col = 0;
      for (let i = Math.trunc(offset), n = GW * 16; i < n; i++) {
        if (i !== 0 && i % GW === 0) { if (offset) i = Math.trunc(f(i + offset)); row++; col = 0; }
        const a = i < 224 ? R.data[i * N + g.i] : 0;
        const X = x + col, Y = y + row;
        if (a > 12 && X >= 0 && X < S.w && Y >= 0 && Y < S.h) blend(S.px, Y * S.w + X, c, a);
        col++;
      }
      if (offset > 0) { x = Math.trunc(f(x - offset)); offset = 0; }
      x = Math.trunc(x + g.a);
    }
    return x;
  };

  const copy = i => { const m = images[i]; return { w: m.w, h: m.h, px: m.px.slice() }; };
  const title = (S, t, name) => {
    const end = R.text(S, name, t.x, t.y, t.limit, t.color);
    if (t.line) line(S, t.line.x, t.line.y, end - t.x, t.line.color);
  };

  R.first = sel => Math.max(0, sel - 6);
  // folder: {name, items:[{name, icon, on, sep}]}
  R.top = (folder, sel, isMain, offset = 0) => {
    const t = isMain ? D.main : D.sub, S = copy(t.plate), r = D.row;
    title(S, t, folder.name);
    const from = R.first(sel);
    const items = folder.items, some = items.some(i => !i.fixed);
    items.slice(from, from + 8).forEach((it, k) => {
      const on = from + k === sel && some, y = r.y + k * r.pitch;
      const m = images[D.strips[R.icon(it)][on ? 1 : 0][k]];
      S.px.set(m.px, y * S.w);
      const ty = y + r.ty, un = c565(r.unsel);
      const c = on ? r.over : un;                                         // the cursor dims the line
      if (it.sep & 1 && c !== null) line(S, r.x - 20, ty - 1, 320, c, it.sep & 4);
      R.text(S, it.name, r.x, ty, r.limit, from + k === sel ? r.sel : r.unsel, on ? offset : 0);
      if (it.sep & 2) line(S, r.x - 20, ty + 16, 320, un, it.sep & 8);
    });
    return S;
  };
  R.icon = it => it.on && it.type === 'check' && it.icon === D.kinds.check?.icon ? D.kinds.on.icon : it.icon;
  R.bottom = it => images[it ? it.bottom[it.note || it.keys ? 1 : 0] : D.kinds.text.bottom[0]];

  // ---- the note window (TextBox)
  R.lines = text => {
    const max = D.note.box[2] - 4 - 12, out = [];
    const T = [...(function* () { for (const p of parts(text)) yield p; })()];
    let s = 0;
    out.push(0);
    while (T[s] && T[s].nl === 10) { out.push(s); s++; }
    // width of a word, with the space after it; [next, width], next = null at the end of the text
    const word = (i, limit) => {
      if (i >= T.length) return [null, 0];
      let w = 0;
      while (true) {
        if (i >= T.length) return [null, w];
        const p = T[i];
        if (p.nl === 10) break;
        if (!p.ch && !p.nl) { i++; continue; }
        const g = glyph(p.ch || '\r');
        w += g.w; i++;
        if (p.ch === ' ') break;
        if (limit && w > limit) { i--; break; }
      }
      return [i, w];
    };
    let str = s, done = false;
    while (str !== null && str < T.length && !done) {
      if (T[str].nl === 10) str++;
      let k = str, w = 0;
      while (w < max && k !== null) {
        str = k;
        let ww;
        [k, ww] = word(k);
        if (ww > max) { [str] = word(str, max); break; }
        w += ww;
        if (k === null) { if (w >= max) out.push(str); done = true; break; }
        if (T[k] && T[k].nl === 10 && w < max) { str = k; break; }
        if (w >= max) break;
      }
      if (done) break;
      out.push(str);
    }
    return { T, at: out };
  };
  const join = a => a.map(p => p.ch ?? ('color' in p ? (p.color ? '\x1b' + String.fromCharCode(...p.color) : '\x18')
    : p.nl ? '' : '\x11' + String.fromCharCode(p.skip & 255, p.skip >> 8))).join('');
  // drawn over the menu S, as the plugin does
  R.note = (S, item, scroll = 0) => {
    const n = D.note, [bx, by, bw, bh] = n.box, t = n.title, w = images[n.plate];
    for (let y = 0; y < bh; y++) S.px.set(w.px.subarray(y * bw, y * bw + bw), (by + y) * S.w + bx);
    const end = R.text(S, item.name, t.x, t.y, t.limit, t.color);
    if (n.line) line(S, n.line.x, n.line.y, Math.min(end - t.x, n.line.max), n.line.color);
    const { T, at } = R.lines(item.note + (item.keys || ''));
    const count = at.length + (at[at.length - 1] === null ? 0 : 1);
    let lines = Math.floor((bh - 10) / 16) - 1, bar = false;
    if (count - 1 <= lines) lines = count; else bar = true;
    const state = { color: n.text.color };
    const last = Math.min(scroll + lines, count - 1);
    for (let i = scroll, y = n.text.y; i < last; i++, y += 16)
      R.text(S, join(T.slice(at[i], at[i + 1] ?? T.length)), n.text.x, y, n.text.limit, state.color, 0, state);
    if (bar) {
      const h = bh - 10, pad = f(h / (16 * (count - 1))), size = Math.max(5, Math.trunc(f(pad * h)));
      const x = bx + D.note.box[2] - 8;
      let y = by + 5;
      const v = (x, y, h, c) => { for (let i = 0; i < h; i++) line(S, x, y + i, 1, c); };
      v(x, y + 1, h - 2, c565([192, 192, 192])); v(x + 1, y, h, c565([192, 192, 192])); v(x + 2, y + 1, h - 2, c565([192, 192, 192]));
      y = Math.min(y + Math.trunc(f(f(pad * 16) * scroll)), by + 5 + h - size);
      v(x, y + 1, size - 2, c565([105, 105, 105])); v(x + 1, y, size, c565([105, 105, 105])); v(x + 2, y + 1, size - 2, c565([105, 105, 105]));
    }
    S.scrolls = bar ? count - lines : 0;
    return S;
  };

  R.paint = (canvas, S) => {
    const g = canvas.getContext('2d'), im = g.createImageData(S.w, S.h);
    for (let i = 0, o = 0; i < S.px.length; i++, o += 4) {
      const v = S.px[i], r = v >> 11, gr = v >> 5 & 63, b = v & 31;
      im.data[o] = r << 3 | r >> 2; im.data[o + 1] = gr << 2 | gr >> 4; im.data[o + 2] = b << 3 | b >> 2; im.data[o + 3] = 255;
    }
    canvas.width = S.w; canvas.height = S.h;
    g.putImageData(im, 0, 0);
  };
  return R;
}
