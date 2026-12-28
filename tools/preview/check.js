// draws the screens that check.py asks for with the page's own renderer
const fs = require('fs'), zlib = require('zlib'), path = require('path');
const makeRenderer = new Function(fs.readFileSync(path.join(__dirname, 'render.js'), 'utf8') + '\nreturn makeRenderer;')();
const { data, jobs } = JSON.parse(fs.readFileSync(0, 'utf8'));
const R = makeRenderer(data, async b => new Uint8Array(zlib.inflateSync(b)));
R.load().then(() => {
  const out = jobs.map(j => j.do === 'top' ? R.top(j.folder, j.sel, j.main) : j.do === 'note' ? R.note(R.top(j.folder, 0, true), j.item, j.scroll) : R.bottom(j.item));
  process.stdout.write(out.map(S => zlib.deflateSync(Buffer.from(S.px.slice().buffer)).toString('base64')).join('\n'));
});
