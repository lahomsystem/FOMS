// 생산 도면 펜 기록 쓰는 상태(설계서 2026-11-28-production-pen-record §6-3) — 서버가 그린 진짜 판(argv[2], 스위치 켬 · 카드 note 흉내) 위에서
// 보기 JS 둘(viewer → zoom)을 돌리고, [기록 쓰기]가 script 태그로 받는 쓰기 JS 둘(pen-ink → pen)을 그 자리에서 돌린다.
// tests/domains/test_production_pen_record_screen.py 가 부른다. want = argv[3] {steps, get_note, writes:[result…], natural:{w,h}}.
// step: {do:'open', no} 카드 그림 누름 · {do:'write'} [기록 쓰기] · {do:'pointer', type:'pen'|'touch'|'mouse', path:[[x,y]…]} 쓰는 층 위 한 획
// (쓰는 층 rect = 좌표 기준 크기라 x · y 가 곧 기록 좌표) · {do:'tool'|'color'|'width', v} · {do:'btn', v} 쓰는 줄 단추(undo · redo · save · cancel ·
// keep · drop · fit) · {do:'text', x, y, value} 글 놓기 · {do:'synced'} 30초 받아 오기 뒤 카드 고침 사건 · {do:'escape'} · {do:'show', v} ·
// {do:'sheet', i} · {do:'release'} 붙잡아 둔 저장 응답 풀기. 쓰기 응답은 writes 를 차례로(hold:true 면 release 까지 붙잡음).
// 2026-11-29 펜 입력(닿음 문 · 손날 문): {do:'ev', list:[{t:'pointer…', k, x, y, b(buttons), p(pressure), id, btn(button — move 는 늘 -1)} | {t:'touch…', all:[[id,x,y,r]…], ch:[…]}]}
// 쓰는 층 위 날 사건 · {do:'wait', ms} 시계 앞으로(Date.now) · want.search = 주소 ?뒤(진단 띠 ?pendebug=1). 그림 rect 는 확대 transform 을 따른다.
// 2026-12-10 태블릿 앱 다리(android/foms-tablet/BRIDGE.md): want.native = FomsTabletNative.postMessage 기록 · want.app = FomsTabletApp 꼴({proto}) + 가짜 rAF(걸음마다 한 프레임) ·
// PointerEvent · 무대 dispatchEvent. {do:'native', msg} = 앱이 recv 를 부름. 모습 native = {sent(보낸 메시지), state(FomsPenNative.state())}. want.get_reply = 기록 GET 답 통째(거절 시험) · {do:'img_error'} 그림을 못 받음 · {do:'late'} 걸어 둔 시계(setTimeout)를 모두 울림. 모습 unsaved = fomsUnsaved.pen() · told = 문서에 쏜 사건.
// 결과는 stdout JSON {out: [step 마다 모습]}.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const { fakeDom } = require('./production_fake_dom.js');

const root = path.resolve(__dirname, '..', '..');
const html = fs.readFileSync(process.argv[2], 'utf8');
const want = JSON.parse(process.argv[3]);
const D = fakeDom();
function parts(sel) { return sel.trim().match(/(?:[^\s"'[\]]+|\[[^\]]*\])+/g) || []; }
function under(n, scope) { for (let p = n.parentNode; p; p = p.parentNode) { if (p === scope) { return true; } } return false; }
function matchDesc(n, list) {
  if (!n.matches(list[list.length - 1])) { return false; }
  let i = list.length - 2;
  for (let p = n.parentNode; p && p.tag && i >= 0; p = p.parentNode) { if (p.matches(list[i])) { i -= 1; } }
  return i < 0;
}
function all(scope, sel) {
  const out = [];
  (function walk(node) { node.children.forEach((c) => { if (c.tag) { out.push(c); walk(c); } }); })(scope);
  const groups = sel.split(',').map(parts);
  return out.filter((n) => under(n, scope) && groups.some((g) => matchDesc(n, g)));
}
function cloneText() { return { tag: null, children: [], parentNode: null, textContent: this.textContent, cloneNode: cloneText }; }
const loaded = [];
function deep(n) {
  if (n && !n.tag && !n.cloneNode) { n.cloneNode = cloneText; }
  if (!n || !n.tag || n.__deep) { return n; }
  n.__deep = true;
  if (!n.style) { n.style = {}; }
  n.querySelectorAll = (sel) => all(n, sel);
  n.querySelector = (sel) => all(n, sel)[0] || null;
  const add = n.appendChild.bind(n);
  n.appendChild = (c) => {
    if (n.text !== null && n.text !== '') { // 브라우저처럼 textContent 글도 마디로 남긴다(글 뒤에 점을 붙이는 장 묶음 단추)
      const t = n.text;
      n.text = null;
      n.children.push({ tag: null, children: [], parentNode: n, textContent: t, cloneNode: cloneText });
    }
    add(c); deep(c); (c.children || []).forEach(deep);
    if (c.tag === 'script' && n === head) { runScript(c); }
    return c;
  };
  n.children.forEach(deep);
  return n;
}
const body = deep(D.parse(html));
const head = deep(D.makeEl('head'));
const natural = Object.assign({ w: 1400, h: 1000 }, want.natural || {});
const calls = { gets: [], writes: [], timers: 0, told: [], late: {} };
let held = null;
const queue = (want.writes || []).slice();
const winListeners = {};
let clock = want.clock || 1000000; // want.clock = 실제 날짜(ms) — 날짜로 켜지는 펜 로그 시험
const intervals = []; // 걸음마다 한 번씩 돈다(진단 띠 보이기 · 숨기기)

function svgRect(n) { // 쓰는 층 rect = viewBox 크기(보이는 px = 기록 좌표)
  const vb = String(n.getAttribute('viewBox') || '0 0 10 10').split(/\s+/).map(Number);
  return { left: 0, top: 0, width: vb[2], height: vb[3], right: vb[2], bottom: vb[3] };
}
function hitTest(x, y) { // 지우개 — 댄 자리에서 가장 가까운 기록 한 개(굵은 투명 선 폭 30). 선은 path d(중점 곡선 — 12-10)의 점들
  const live = stage.querySelector('[data-pp-live]'); // 진짜 브라우저처럼 맨 위 쓰는 동안 캔버스가 적중을 안 껐으면 그 캔버스를 맞힌다(선을 못 찾는다)
  if (live && !(live.style && live.style.pointerEvents === 'none')) { return live; }
  let best = null;
  let bestD = 22;
  body.querySelectorAll('[data-pp-o]').forEach((g) => {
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
function canvas() {
  const c = D.makeEl('canvas');
  const ops = [];
  const g = new Proxy({}, { get: (t, k) => (k in t ? t[k] : (...a) => ops.push([k].concat(a))), set: (t, k, v) => { t[k] = v; ops.push(['=' + String(k), v]); return true; } });
  c.getContext = () => g;
  c.toBlob = (cb, type) => cb({ fake: 'png', type, width: c.width, height: c.height, ops: ops.length });
  return c;
}
const document = {
  body, head,
  querySelector: (s) => body.querySelector(s), querySelectorAll: (s) => body.querySelectorAll(s),
  createElement: (t) => (t.toLowerCase() === 'canvas' ? canvas() : deep(D.makeEl(t.toLowerCase()))),
  createElementNS: (ns, t) => {
    const n = deep(D.makeEl(t));
    if (t === 'svg') { n.getBoundingClientRect = () => svgRect(n); }
    return n;
  },
  elementFromPoint: (x, y) => hitTest(x, y),
  addEventListener(t, f) { (D.docListeners[t] = D.docListeners[t] || []).push(f); }, dispatchEvent(e) { calls.told.push({ type: e.type, detail: e.detail }); return true; }, removeEventListener() {}, contains: () => true,
};
class FormData {
  constructor() { this.entries = []; }
  append(k, v, name) { this.entries.push([k, v, name || null]); }
}
function resolveWrite() {
  const r = queue.shift();
  return r || { ok: true, kind: 'ok', status: 200, data: { success: true, data: { note: { id: 11, version: 1, view_url: '/api/files/view/orders/1/production/n1.png', by: '김재단', at: '11/28 10:00' } }, error: null }, message: '' };
}
const ctx = {
  console, JSON, Math, Object, Array, String, Number, Boolean, Error, Proxy, Promise, isNaN, isFinite, encodeURIComponent, document, FormData, Blob: class { constructor(parts, opts) { this.blob = parts.join(''); this.type = (opts && opts.type) || ''; } }, // 12-17 기록 원본 파일 칸
  Date: { now: () => clock }, location: { search: want.search || '' }, setInterval: (f) => intervals.push(f),
  setTimeout: (f) => { calls.timers += 1; calls.late[calls.timers] = f; return calls.timers; }, clearTimeout: (id) => { delete calls.late[id]; }, clearInterval: (id) => { intervals[id - 1] = () => {}; }, CustomEvent: function CustomEvent(type, init) { this.type = type; this.detail = init && init.detail; },
  fomsUiZoom: () => want.ui_zoom || 1, localStorage: want.storage ? { getItem: (k) => (k in want.storage ? want.storage[k] : null), setItem: (k, v) => { want.storage[k] = v; } } : undefined, // 지우개 크기 저장(있을 때만)
  fomsCsrfToken: () => 'tok-1',
  open: () => null,
  addEventListener(t, f) { (winListeners[t] = winListeners[t] || []).push(f); },
  fetch: (url, opts) => {
    calls.gets.push({ url, method: (opts && opts.method) || 'GET' });
    const note = want.get_note === undefined ? null : want.get_note;
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(want.get_reply || { success: true, data: { note }, error: null }) });
  },
  fomsMutationFetch: (url, opts) => {
    const b = opts.body;
    const form = b && b.entries ? b.entries.map((e) => ({ k: e[0], v: typeof e[1] === 'string' ? e[1] : e[1], name: e[2] })) : null;
    calls.writes.push({ url, method: opts.method, json: typeof b === 'string' ? JSON.parse(b) : null, form, headers: opts.headers || null, timeoutMs: opts.timeoutMs || null });
    const r = queue.length && queue[0].hold ? (queue.shift(), null) : resolveWrite();
    if (r) { return Promise.resolve(r); }
    return new Promise((ok) => { held = ok; });
  },
};
ctx.window = ctx;
const sent = []; let rafs = []; // 앱 다리 — 웹이 앱에 보낸 메시지 · 가짜 rAF
if (want.native) { ctx.FomsTabletNative = { postMessage: (m) => sent.push(JSON.parse(m)) }; }
if (want.app) {
  Object.assign(ctx, { FomsTabletApp: Object.assign({ app: '0.2.0' }, want.app), devicePixelRatio: 2, cancelAnimationFrame: () => {},
    requestAnimationFrame: (f) => { rafs.push(f); return rafs.length; }, PointerEvent: function PointerEvent(type, init) { Object.assign(this, init, { type }); } });
}
vm.createContext(ctx);
function runFile(rel) {
  const f = path.join(root, rel);
  vm.runInContext(fs.readFileSync(f, 'utf8'), ctx, { filename: f });
}
function runScript(tag) { // [기록 쓰기]가 단 script 태그 — 핀을 떼고 그 파일을 돌린 뒤 load
  const src = tag.getAttribute('src') || '';
  loaded.push(src);
  runFile(src.replace(/^\/static\//, 'static/').replace(/\?.*$/, ''));
  (tag.listeners.load || []).forEach((f) => f({ type: 'load' }));
}

const viewer = body.querySelector('[data-pp-viewer]');
const stage = viewer.querySelector('[data-pp-v-zoom]');
const img = viewer.querySelector('[data-pp-v-img]');
Object.defineProperty(img, 'src', { get() { return this.getAttribute('src') || ''; }, set(v) { this.setAttribute('src', v); } });
Object.assign(img, { style: { transform: '' }, complete: true, naturalWidth: natural.w, naturalHeight: natural.h, offsetLeft: 20, offsetTop: 10, offsetWidth: 700, offsetHeight: 500 });
stage.style = {}; stage.setPointerCapture = () => {};
stage.dispatchEvent = (ev) => { D.dispatch(stage, ev.type, Object.assign({}, ev)); return true; };
const capFirst = {}; // 진짜 브라우저처럼 무대의 capture 리스너가 먼저 돈다(pen-live.js 가 pen-ink.js 앞에서 캔버스 적중을 끈다 — 12-01 지우개 단추)
stage.addEventListener = function (t, f, cap) {
  const list = (this.listeners[t] = this.listeners[t] || []);
  if (cap === true || (cap && cap.capture)) { capFirst[t] = (capFirst[t] || 0) + 1; list.splice(capFirst[t] - 1, 0, f); } else { list.push(f); }
};
stage.getBoundingClientRect = () => ({ left: 0, top: 0, width: 800, height: 600, right: 800, bottom: 600 });
img.getBoundingClientRect = () => { // 확대 transform(scale)을 따른다 — 가운데(400, 300) 기준
  const m = /scale\(([\d.]+)\)/.exec(img.style.transform || '');
  const k = m ? Number(m[1]) : 1;
  return { left: 400 - 350 * k, top: 300 - 250 * k, width: 700 * k, height: 500 * k, right: 400 + 350 * k, bottom: 300 + 250 * k };
};
const textBox = viewer.querySelector('[data-pp-ptext]');
if (textBox) { textBox.value = ''; textBox.style = {}; }

['parts-viewer', 'parts-swipe', 'parts-zoom', 'pen-owners'].concat(want.rq ? ['drawing-request', 'rq-image'] : []).forEach((n) => runFile('static/js/production/foms-production-' + n + '.js')); // 펜 켬 화면처럼 이름 단추 JS 도(12-19) · want.rq = 수정 요청 창 JS
const q =(sel) => viewer.querySelector(sel);
const txt = (n) => (n ? String(n.textContent || '').replace(/\s+/g, ' ').trim() : ''); const meId = () => String(ctx.FomsPartsBoard.cfg.me_id); const meOr = (v) => (v === meId() ? 'me' : v);
function pressed(sel) { const n = viewer.querySelectorAll(sel).find((b) => b.getAttribute('aria-pressed') === 'true'); return n || null; }
function pathPts(d) { // 선 path d(중점 곡선 — 12-10) → 기록 점 'x,y x,y'(M 첫 점 · Q 조절점 · L 끝 점이 곧 기록 점이다)
  const out = [];
  const re = /([MQL])\s*([^MQL]*)/g;
  for (let m = re.exec(d); m; m = re.exec(d)) { const v = m[2].trim().split(/[\s,]+/).map(Number); out.push(v[0] + ',' + v[1]); }
  return out.join(' ');
}
function snap(extra) {
  const pen = ctx.FomsPen;
  const save = q('[data-pp-pen="save"]');
  const toast = q('[data-pp-ptoast]');
  const ink = stage.querySelector('[data-pp-ink]');
  const card = want.card_no ? body.querySelectorAll('[data-pp-card]').find((c) => c.getAttribute('data-no') === String(want.card_no)) : null;
  const objs = stage.querySelectorAll('[data-pp-o]').map((g) => {
    const vis = g.children.filter((c) => c.tag);
    const line = vis.find((c) => c.tag === 'path' && c.getAttribute('stroke') !== 'transparent') || vis[0];
    return { tag: line.tag, stroke: line.getAttribute('stroke') || line.getAttribute('fill'), points: line.getAttribute('d') ? pathPts(line.getAttribute('d')) : '', text: txt(line) };
  });
  const bar = (sel) => { const n = q(sel); return n ? n.hidden : null; };
  return Object.assign({
    editing: !!(pen && pen.editing()), edit_cls: (viewer.getAttribute('class') || '').split(/\s+/).includes('is-pen-edit'),
    view_hidden: bar('[data-pp-pview]'), edit_hidden: bar('[data-pp-pedit]'), ask_hidden: bar('[data-pp-pask]'), vbot_hidden: bar('.pp-vbot'),
    ink: !!ink, objs, src: img.getAttribute('src'), hidden: viewer.hidden,
    save: save ? { disabled: !!save.disabled, text: txt(save) } : null,
    undo: q('[data-pp-pen="undo"]') ? q('[data-pp-pen="undo"]').disabled : null,
    redo: q('[data-pp-pen="redo"]') ? q('[data-pp-pen="redo"]').disabled : null,
    tool: pressed('[data-pp-tool]') ? pressed('[data-pp-tool]').getAttribute('data-pp-tool') : null,
    colors_off: q('[data-pp-colors]') ? q('[data-pp-colors]').classList.contains('is-off') : null,
    widths_off: q('[data-pp-widths]') ? q('[data-pp-widths]').classList.contains('is-off') : null, sizes_hidden: q('[data-pp-eraser-sizes]') ? q('[data-pp-eraser-sizes]').hidden : null, slider_hidden: q('[data-pp-width-slider]') ? q('[data-pp-width-slider]').hidden : null, eraser: pressed('[data-pp-eraser]') ? pressed('[data-pp-eraser]').getAttribute('data-pp-eraser') : null, store: want.storage ? Object.assign({}, want.storage) : null,
    toast: toast && !toast.hidden ? txt(toast) : '', title: txt(q('[data-pp-pen-title]')),
    sheets: viewer.querySelectorAll('[data-pp-sheet]').map((b) => ({ text: txt(b), pressed: b.getAttribute('aria-pressed'), label: b.getAttribute('aria-label'), dot: !!b.querySelector('.pp-pdot') })),
    meta: q('[data-pp-pmeta]') && !q('[data-pp-pmeta]').hidden ? txt(q('[data-pp-pmeta]')) : null,
    show: q('[data-pp-pshow]') && !q('[data-pp-pshow]').hidden ? meOr((pressed('[data-pp-show]') || { getAttribute: () => '' }).getAttribute('data-pp-show')) : null, // 내 기록 = 'me'(12-19 이름 단추)
    write: q('[data-pp-pen-open]') ? { hidden: q('[data-pp-pen-open]').hidden, text: txt(q('[data-pp-pen-open]')) } : null,
    zoom: ctx.FomsPartsZoom ? ctx.FomsPartsZoom.state() : null, moved: [img, ink].map((n) => (n && n.style.transform) || ''), inking: !!(pen && pen.inking()), text_open: textBox ? !textBox.hidden : null,
    dbg: body.querySelector('[data-pp-pendbg]') ? { hidden: body.querySelector('[data-pp-pendbg]').hidden, text: body.querySelector('[data-pp-pendbg]').textContent } : null,
    unsaved: ctx.fomsUnsaved && ctx.fomsUnsaved.pen ? ctx.fomsUnsaved.pen() : null, told: calls.told.slice(), loaded: loaded.slice(), gets: calls.gets.slice(), writes: calls.writes.slice(), has_pen: !!ctx.FomsPen, names: viewer.querySelectorAll('[data-pp-show]').map(txt),
    req: q('[data-pp-note-req]') ? q('[data-pp-note-req]').hidden : null, pen_note: ctx.FomsPenOwners && ctx.FomsPartRequest ? ctx.FomsPenOwners.penNote(ctx.FomsPartRequest.state()) : null,
    rq: ((b) => (b ? { open: !body.querySelector('[data-pp-rq]').hidden, hidden: b.hidden, cap: txt(b.querySelector('[data-pp-rq-pen-cap]')) } : null))(body.querySelector('[data-pp-rq-pen]')),
    big: ((b) => (b ? { hidden: b.hidden, src: b.querySelector('[data-pp-rq-big-img]').getAttribute('src') || null } : null))(body.querySelector('[data-pp-rq-big]')), // 수정 요청 창 큰 그림 칸(rq-image.js)
    card: card ? { v: card.getAttribute('data-note-v'), by: card.getAttribute('data-note-by'), at: card.getAttribute('data-note-at'), url: card.getAttribute('data-note-url'), tag: !!card.querySelector('[data-pp-ptag]'), aria: card.querySelector('[data-pp-open]').getAttribute('aria-label') } : null,
  }, extra || {});
}
function pointer(type, pts) {
  const id = 7;
  const ev = (t, xy) => D.dispatch(stage, t, { pointerId: id, pointerType: type, button: 0, clientX: xy[0], clientY: xy[1], cancelable: true });
  const first = ev('pointerdown', pts[0]);
  pts.slice(1).forEach((xy) => ev('pointermove', xy));
  ev('pointerup', pts[pts.length - 1]);
  return first.defaultPrevented;
}
function raw(o) { // 날 사건 하나 — pointer 는 buttons · pressure 를 준 것만 싣는다(옛 걸음과 같게), touch 는 Touch 꼴(반지름 r)
  if (o.t.indexOf('touch') === 0) {
    const mk = (a) => ({ identifier: a[0], clientX: a[1], clientY: a[2], radiusX: a[3] || 0, radiusY: a[3] || 0 });
    return D.dispatch(stage, o.t, { touches: (o.all || []).map(mk), changedTouches: (o.ch || []).map(mk), cancelable: true });
  }
  const ex = { pointerId: o.id || 7, pointerType: o.k || 'pen', button: o.t === 'pointermove' ? -1 : (o.btn || 0), clientX: o.x, clientY: o.y, cancelable: true };
  if (o.b !== undefined) { ex.buttons = o.b; }
  if (o.p !== undefined) { ex.pressure = o.p; }
  if (o.w !== undefined) { ex.width = o.w; ex.height = o.w; }
  return D.dispatch(stage, o.t, ex);
}
const flush = () => new Promise((ok) => setImmediate(ok));

(async () => {
  const out = [];
  for (const s of want.steps) {
    let extra = { do: s.do };
    if (s.do === 'open') {
      const card = body.querySelectorAll('[data-pp-card]').find((c) => c.getAttribute('data-no') === String(s.no));
      want.card_no = s.no;
      D.dispatch(card.querySelector('[data-pp-open]'), 'click');
      extra.view_url = card.getAttribute('data-big-url') || card.getAttribute('data-view-url'); // 크게 보기 · 쓰기가 부르는 원본 주소(있으면 가벼운 것)
      extra.note_url = card.getAttribute('data-note-url');
    } else if (s.do === 'write') {
      D.dispatch(q('[data-pp-pen-open]'), 'click');
    } else if (s.do === 'pointer') {
      extra.prevented = pointer(s.type || 'pen', s.path);
    } else if (s.do === 'width') { // 12-16 굵기 밀대 — 값을 넣고 input 사건
      const r = q('[data-pp-width-range]'); r.value = String(s.v); D.dispatch(r, 'input');
    } else if (s.do === 'tool' || s.do === 'color' || s.do === 'eraser') {
      D.dispatch(q('[data-pp-' + s.do + '="' + s.v + '"]'), 'click');
    } else if (s.do === 'btn') {
      D.dispatch(q('[data-pp-pen="' + s.v + '"]'), 'click');
    } else if (s.do === 'text') {
      pointer('pen', [[s.x, s.y]]);
      extra.box_open = !textBox.hidden;
      textBox.value = s.value;
      D.dispatch(textBox, 'keydown', { key: 'Enter' });
    } else if (s.do === 'synced') {
      (D.docListeners['foms:part-card-updated'] || []).forEach((f) => f({ type: 'foms:part-card-updated' }));
    } else if (s.do === 'escape') {
      (D.docListeners.keydown || []).forEach((f) => f({ type: 'keydown', key: 'Escape' }));
    } else if (s.do === 'show' || s.do === 'click') { // show v: 'orig' · 'me'(내 기록) · 주인 번호 — click v = 화면 아무 단추 고르개(12-19 [도면팀에 수정 요청])
      D.dispatch(s.do === 'click' ? body.querySelector(s.v) : q('[data-pp-show="' + (s.v === 'me' ? meId() : s.v) + '"]'), 'click');
    } else if (s.do === 'sheet') {
      D.dispatch(q('[data-pp-sheet="' + s.i + '"]'), 'click');
    } else if (s.do === 'ev') {
      s.list.forEach(raw);
    } else if (s.do === 'native') { ctx.FomsTabletApp.recv(s.msg);
    } else if (s.do === 'img_error') { D.dispatch(img, 'error');
    } else if (s.do === 'late') { const due = calls.late; calls.late = {}; Object.keys(due).forEach((k) => due[k]());
    } else if (s.do === 'wait') { clock += s.ms;
    } else if (s.do === 'release') {
      const ok = held;
      held = null;
      if (ok) { ok(resolveWrite()); }
    }
    for (let i = 0; i < 6; i += 1) { await flush(); }
    intervals.forEach((f) => f());
    for (let k = 0; k < 2; k += 1) { const frame = rafs; rafs = []; frame.forEach((f) => f(clock)); } // 두 프레임 — 다리 ack 는 SVG 가 그려진 다음 프레임에 간다
    if (want.native) { extra.native = { sent: sent.slice(), state: ctx.FomsPenNative ? ctx.FomsPenNative.state() : null }; }
    out.push(snap(extra));
  }
  process.stdout.write(JSON.stringify({ out }));
})().catch((e) => { process.stderr.write(String(e && e.stack || e)); process.exit(1); });
