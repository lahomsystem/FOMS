// 생산 도면 펜 기록 그리기 몫(pen-live.js · pen-ink.js — 2026-11-29 쓸 때 지연) Node 확인 — 쓰는 층 하나를 가짜 DOM 위에 만들어
// 지어낸 사건 줄(펜 · 형광펜 · 화살표 · 텍스트 · 지우개 · 되돌리기 · 다시 하기 · 한도 · 다시 열기 · PNG)을 넣고 걸음마다 값을 낸다.
// tests/domains/test_production_pen_live.py 가 부른다. argv[2] = JSON {files:[돌릴 JS 경로…], steps:[…]}.
// step: {do:'stroke', tool, color, width, path:[[x,y]…], co(사건 하나에 묶을 점 수), pred:[[x,y]…](사건마다 예측 점)} · {do:'undo'|'redo'|'png'|'reopen'} ·
// {do:'text', x, y, value} · {do:'fill', n}(짧은 선 n 개). 쓰는 층 rect = viewBox × scale(argv 의 scale — 없으면 1, 2 = 두 배 확대)라 scale 1 이면 x · y 가 곧 기록 좌표다.
// 결과 stdout JSON {out:[{objs, svg, undo, redo, dirty, png, writes:{down, move, up}, json:{down, dirty}, live, calls(쓰는 캔버스에 부른 이름별 수),
//   trail(step.trace 일 때 — 쓰는 캔버스 moveTo · lineTo · quadraticCurveTo 차례), limit, canvases, stat,
//   opened(앞 걸음 뒤로 getContext 를 부른 값 [꼴, 설정 | null]… — 첫 걸음에는 판을 열 때 부른 것도 든다)}…]}.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const crypto = require('crypto');
const { fakeDom } = require('./production_fake_dom.js');

const root = path.resolve(__dirname, '..', '..');
const want = JSON.parse(process.argv[2]);
const D = fakeDom();
const count = { phase: '', svg: { down: 0, move: 0, up: 0 }, json: { down: 0 }, live: 0, limit: 0 };
const svgNodes = new Set();
const opened = [];
function track(n) { // SVG 마디 쓰기 수 — 어느 걸음(down · move · up) 안에서 고쳤는지
  svgNodes.add(n);
  const set = n.setAttribute.bind(n);
  const add = n.appendChild.bind(n);
  n.setAttribute = (k, v) => { if (count.phase) { count.svg[count.phase] += 1; } return set(k, v); };
  n.appendChild = (c) => { if (count.phase && svgNodes.has(n)) { count.svg[count.phase] += 1; } return add(c); };
  n.style = {};
  return n;
}
function canvas() {
  const c = D.makeEl('canvas');
  const ops = [];
  const g = new Proxy({}, { get: (t, k) => (k in t ? t[k] : (...a) => { ops.push([k].concat(a)); return undefined; }), set: (t, k, v) => { t[k] = v; ops.push(['=' + String(k), v]); return true; } });
  c.getContext = (kind, options) => { opened.push([kind, options || null]); return g; };
  c.ops = ops;
  c.toBlob = (cb) => cb({ ops: crypto.createHash('sha256').update(JSON.stringify(ops)).digest('hex').slice(0, 16), n: ops.length, w: c.width, h: c.height,
    q: ops.filter((o) => o[0] === 'quadraticCurveTo').length, l: ops.filter((o) => o[0] === 'lineTo').length });
  return c;
}
const stage = D.makeEl('button');
stage.style = {};
stage.setPointerCapture = () => {};
stage.getBoundingClientRect = () => ({ left: 0, top: 0, width: 1478, height: 1056, right: 1478, bottom: 1056 });
const add = stage.appendChild.bind(stage);
stage.appendChild = (c) => { if (!c.style) { c.style = {}; } return add(c); };
const img = D.makeEl('img');
Object.assign(img, { style: { transform: '' }, complete: true, naturalWidth: 2956, naturalHeight: 2112, offsetLeft: 0, offsetTop: 0, offsetWidth: 1478, offsetHeight: 1056 });
add(img);
const text = D.makeEl('input');
Object.assign(text, { value: '', style: {}, focus() {} });
text.hidden = true;
const scale = want.scale || 1;
function hitTest(x, y) { // 지우개 — 댄 자리에서 가장 가까운 기록 한 개(굵은 투명 선 폭 30). 선은 path d(중점 곡선 — 12-10)의 점들
  let best = null;
  let bestD = 22;
  stage.querySelectorAll('[data-pp-o]').forEach((g) => {
    g.children.filter((c) => c.tag).forEach((c) => {
      const pts = c.tag === 'text' ? [Number(c.getAttribute('x')), Number(c.getAttribute('y'))]
        : String(c.getAttribute('points') || c.getAttribute('d') || '').replace(/[MQL]/g, ' ').split(/[\s,]+/).filter(Boolean).map(Number);
      for (let i = 0; i + 1 < pts.length; i += 2) {
        const d = Math.hypot(pts[i] - x, pts[i + 1] - y);
        if (d < bestD) { bestD = d; best = c; }
      }
    });
  });
  return best;
}
const realJSON = JSON;
const countingJSON = { parse: realJSON.parse, stringify: (...a) => { if (count.phase in count.json) { count.json[count.phase] += 1; } return realJSON.stringify(...a); } };
const document = {
  createElement: (t) => (t === 'canvas' ? canvas() : D.makeEl(t)),
  createElementNS: (ns, t) => {
    const n = track(D.makeEl(t));
    if (t === 'svg') {
      n.getBoundingClientRect = () => {
        const vb = String(n.getAttribute('viewBox')).split(/\s+/).map(Number);
        return { left: 0, top: 0, width: vb[2] * scale, height: vb[3] * scale, right: vb[2] * scale, bottom: vb[3] * scale };
      };
    }
    return n;
  },
  elementFromPoint: hitTest,
};
const ctx = { console, JSON: countingJSON, Math, Object, Array, String, Number, Boolean, Error, Proxy, Promise, isFinite, document, Date };
ctx.window = ctx;
vm.createContext(ctx);
want.files.forEach((f) => { const p = path.isAbsolute(f) ? f : path.join(root, f); let src = fs.readFileSync(p, 'utf8'); (want.replace || []).forEach(([a, b]) => { src = src.split(a).join(b); }); vm.runInContext(src, ctx, { filename: p }); });

let ink = null;
function make(list, note) {
  if (ink) { ink.destroy(); }
  ink = ctx.FomsPenInk.create({ stage, img, text, onChange: () => {}, onLimit: () => { count.limit += 1; } });
  let done = false;
  ink.mount(list || [], note || null).then(() => { ink.enable(true); done = true; });
  return () => done;
}
function liveOps() { return stage.querySelectorAll('canvas').reduce((n, c) => n + (c.ops ? c.ops.length : 0), 0); }
function liveMarks() { return new Map(stage.querySelectorAll('canvas').map((c) => [c, c.ops.length])); }
function liveSince(marks) { return stage.querySelectorAll('canvas').reduce((all, c) => all.concat(c.ops.slice(marks.get(c) || 0)), []); }
function ev(type, xy, extra) {
  return Object.assign({ pointerId: 7, pointerType: 'pen', button: 0, clientX: xy[0], clientY: xy[1], cancelable: true }, extra || {});
}
function fire(type, e) { count.phase = type === 'pointerdown' ? 'down' : type === 'pointermove' ? 'move' : 'up'; D.dispatch(stage, type, e); count.phase = ''; }
function stroke(s) {
  if (s.tool) { ink.set('tool', s.tool); }
  if (s.color) { ink.set('color', s.color); }
  if (s.width) { ink.set('width', s.width); }
  const pts = s.path;
  const co = s.co || 1;
  fire('pointerdown', ev('pointerdown', pts[0]));
  for (let i = 1; i < pts.length; i += co) {
    const group = pts.slice(i, i + co).map((xy) => ({ clientX: xy[0], clientY: xy[1], timeStamp: 0 }));
    const last = group[group.length - 1];
    const pred = (s.pred || []).map((d) => ({ clientX: last.clientX + d[0], clientY: last.clientY + d[1] }));
    fire('pointermove', ev('pointermove', [last.clientX, last.clientY], { getCoalescedEvents: () => group, getPredictedEvents: () => pred }));
  }
  fire('pointerup', ev('pointerup', pts[pts.length - 1]));
}
function svgShape() { // 쓰는 층 SVG 전체 — 마디마다 태그 · 속성 · 글
  const out = [];
  const svg = stage.querySelector('[data-pp-ink]');
  (function walk(n, d) { n.children.filter((c) => c.tag).forEach((c) => { out.push([d, c.tag, c.attrs, c.text]); walk(c, d + 1); }); })(svg, 0);
  return out;
}
const flush = () => new Promise((ok) => setImmediate(ok));

(async () => {
  const out = [];
  make([], null);
  await flush();
  for (const s of want.steps) {
    count.svg = { down: 0, move: 0, up: 0 };
    count.json = { down: 0, dirty: 0 };
    const ops0 = liveOps();
    const marks = liveMarks();
    let png = null;
    if (s.do === 'stroke') { stroke(s); }
    if (s.do === 'fill') { for (let i = 0; i < s.n; i += 1) { stroke({ tool: 'pen', path: [[10 + (i % 50) * 20, 10 + Math.floor(i / 50) * 20], [14 + (i % 50) * 20, 14 + Math.floor(i / 50) * 20]] }); } }
    if (s.do === 'undo') { ink.undo(); }
    if (s.do === 'redo') { ink.redo(); }
    if (s.do === 'text') { stroke({ tool: 'text', path: [[s.x, s.y]] }); text.value = s.value; ink.commitText(); }
    if (s.do === 'png') { png = await ink.toPng(); }
    if (s.do === 'reopen') { const keep = ink.objects(); const base = ink.base(); make(keep, { base_w: base.w, base_h: base.h }); }
    await flush();
    const drawn = liveSince(marks);
    const calls = {};
    drawn.forEach((o) => { calls[o[0]] = (calls[o[0]] || 0) + 1; });
    count.phase = 'dirty';
    const dirty = ink.dirty();
    count.phase = '';
    out.push({ do: s.do, objs: ink.objects(), base: ink.base(), svg: svgShape(), undo: ink.canUndo(), redo: ink.canRedo(), dirty, png,
      writes: count.svg, json: count.json, live: liveOps() - ops0, calls, trail: s.trace ? drawn.filter((o) => /^(moveTo|lineTo|quadraticCurveTo|stroke|clearRect|drawImage)$/.test(o[0])).map((o) => o.map((v) => (typeof v === 'object' ? 'el' : v))) : null,
      limit: count.limit, canvases: stage.querySelectorAll('canvas').length, opened: opened.splice(0),
      stat: ctx.FomsPenStat ? ctx.FomsPenStat.line() : null });
  }
  process.stdout.write(realJSON.stringify({ out }));
})().catch((e) => { process.stderr.write(String(e && e.stack || e)); process.exit(1); });
