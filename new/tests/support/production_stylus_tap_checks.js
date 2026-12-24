// 생산 화면 펜으로 찍기(static/js/production/foms-production-stylus-tap.js) — 작은 가짜 화면(상자 자리 · 잡기/거품 단계 · elementFromPoint) 위에서
// 안드로이드 크롬 펜 사건 줄을 흉내 낸다. tests/domains/test_production_stylus_tap.py 가 부른다.
// argv[2] = {load: 참이면 찍기 JS 를 싣는다(거짓 = 옛 코드), search: location.search, cases: [{name, scene, way, at, jitter, dur, click, cancel, pressure0, palm, after, target}]}
// palm = 펜을 댄 동안 손날(touch)이 무대에 닿음 · after = 펜 찍기 바로 뒤 손가락으로 누를 다른 단추
// way: 'pen' | 'touch' | 'mouse'. click = 브라우저가 click 을 내는가(안드로이드: 펜 slop 12dp · 500ms 안일 때만). cancel = 끌기로 끝남(pointercancel 뒤 touchend).
// 결과 stdout JSON {out: [{name, fired:{단추 이름: 횟수}, strokes, line}]}.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.resolve(__dirname, '..', '..');
const want = JSON.parse(process.argv[2]);

function matchOne(el, sel) { // tag · [a] · [a="v"] · tag[a="v"] 꼴만(찍기 JS 가 쓰는 고르개)
  const m = sel.trim().match(/^([a-z]*)((?:\[[^\]]+\])*)$/);
  if (!m) { throw new Error('selector ' + sel); }
  if (m[1] && el.tag !== m[1]) { return false; }
  return (m[2].match(/\[[^\]]+\]/g) || []).every((part) => {
    const a = part.slice(1, -1).match(/^([\w-]+)(?:="([^"]*)")?$/);
    return a[2] === undefined ? a[1] in el.attrs : el.attrs[a[1]] === a[2];
  });
}
function matches(el, sel) { return sel.split(',').some((s) => matchOne(el, s)); }

function makeWorld(search) {
  let clock = 1000;
  const all = [];
  const win = { listeners: {}, parent: null };
  const doc = { listeners: {}, parent: win, nodeType: 9 };
  function El(tag, attrs, rect, parent, name) {
    this.tag = tag; this.attrs = attrs || {}; this.rect = rect; this.parent = parent || null; this.parentNode = this.parent; this.name = name || '';
    this.listeners = {}; this.nodeType = 1; this.isConnected = true; this.disabled = 'disabled' in this.attrs;
    this.parentElement = this.parent && this.parent.nodeType === 1 ? this.parent : null;
    this.classList = { set: new Set(String(this.attrs['class'] || '').split(' ').filter(Boolean)), contains: (c) => this.classList.set.has(c), toggle: (c, on) => { if (on) { this.classList.set.add(c); } else { this.classList.set.delete(c); } } };
    all.push(this);
  }
  El.prototype.closest = function (sel) { for (let n = this; n && n.nodeType === 1; n = n.parent) { if (matches(n, sel)) { return n; } } return null; };
  El.prototype.contains = function (o) { for (let n = o; n; n = n.parent) { if (n === this) { return true; } } return false; };
  El.prototype.getAttribute = function (k) { return k in this.attrs ? this.attrs[k] : null; };
  El.prototype.getBoundingClientRect = function () { const r = this.rect; return { left: r[0], top: r[1], right: r[2], bottom: r[3], width: r[2] - r[0], height: r[3] - r[1] }; };
  El.prototype.addEventListener = function (t, fn, o) { (this.listeners[t] = this.listeners[t] || []).push({ fn, capture: o === true || !!(o && o.capture) }); };
  El.prototype.click = function () { if (!this.disabled) { dispatch(this, 'click', {}); } };
  function on(node, t, fn, o) { (node.listeners[t] = node.listeners[t] || []).push({ fn, capture: o === true || !!(o && o.capture) }); }
  function dispatch(target, type, extra) {
    const ev = Object.assign({ type, target, defaultPrevented: false, _stop: false, _now: false,
      preventDefault() { this.defaultPrevented = true; }, stopPropagation() { this._stop = true; }, stopImmediatePropagation() { this._stop = true; this._now = true; } }, extra);
    const chain = [];
    for (let n = target; n; n = n.parent) { chain.push(n); }
    const run = (node, capture) => {
      for (const l of (node.listeners[type] || []).slice()) {
        if (node !== target && l.capture !== capture) { continue; }
        l.fn.call(node, ev);
        if (ev._now) { return; }
      }
    };
    for (let i = chain.length - 1; i > 0 && !ev._stop; i--) { run(chain[i], true); }
    if (!ev._stop) { run(target, null); }
    for (let i = 1; i < chain.length && !ev._stop; i++) { run(chain[i], false); }
    return ev;
  }
  doc.addEventListener = (t, fn, o) => on(doc, t, fn, o);
  doc.elementFromPoint = (x, y) => {
    for (let i = all.length - 1; i >= 0; i--) { const r = all[i].rect; if (all[i].tag !== 'body' && x >= r[0] && x < r[2] && y >= r[1] && y < r[3]) { return all[i]; } }
    return body;
  };
  const body = new El('body', {}, [0, 0, 1280, 720], doc);
  win.addEventListener = (t, fn, o) => on(win, t, fn, o);
  win.location = { search: search || '' };
  win.performance = { now: () => clock };
  win.requestAnimationFrame = (fn) => { fn(clock + 16); return 1; };
  win.document = doc;
  doc.documentElement = null; // body 위는 끝(nodeType 9)
  win.getComputedStyle = (el) => Object.assign({ position: 'static', overflowX: 'visible', overflowY: 'visible' }, el.css);
  return { El, body, doc, win, dispatch, tick: (ms) => { clock += ms; } };
}

function scene(W, name) {
  const fired = {};
  const hit = (n) => () => { fired[n] = (fired[n] || 0) + 1; };
  const btn = (n, rect, attrs, parent) => { const b = new W.El('button', Object.assign({ type: 'button' }, attrs || {}), rect, parent || W.body, n); b.addEventListener('click', hit(n)); return b; };
  const out = { fired, strokes: 0, els: {} };
  if (name === 'edit') { // 쓰기 화면: 머리 줄 52px(단추 44px, 위아래 4px 틈) + 그 아래 무대(펜 pointerdown 을 가져가 선을 긋는다 — pen-ink 약속)
    const bar = new W.El('header', { 'data-pp-pbar': '' }, [0, 0, 1280, 52], W.body);
    const seg = new W.El('span', { 'data-pp-tools': '' }, [8, 4, 130, 48], bar);
    out.els.pen = btn('pen', [10, 4, 58, 48], { 'data-pp-tool': 'pen' }, seg);
    out.els.marker = btn('marker', [60, 4, 118, 48], { 'data-pp-tool': 'marker' }, seg); // 펜 · 형광펜 사이 틈 2px
    out.els.red = btn('red', [130, 4, 170, 48], { 'data-pp-color': '#e11d1d' }, bar);
    out.els.blue = btn('blue', [170, 4, 210, 48], { 'data-pp-color': '#1c62d6' }, bar);
    out.els.fit = btn('fit', [1140, 4, 1194, 48], { 'data-pp-pen': 'fit' }, bar);
    out.els.save = btn('save', [1200, 4, 1248, 48], { 'data-pp-pen': 'save' }, bar);
    out.els.saveOff = btn('saveOff', [1000, 4, 1048, 48], { 'data-pp-pen': 'save', disabled: '' }, bar);
    out.els.undoNext = btn('undoNext', [1050, 4, 1094, 48], { 'data-pp-pen': 'undo' }, bar);
    const stage = new W.El('button', { 'data-pp-v-zoom': '' }, [0, 52, 1280, 720], W.body, 'stage');
    out.els.img = new W.El('img', { 'data-pp-v-img': '' }, [40, 60, 1240, 700], stage, 'img');
    stage.addEventListener('pointerdown', (e) => { if (e.pointerType !== 'touch') { e.preventDefault(); out.strokes += 1; } });
    stage.addEventListener('click', hit('stage'));
  } else if (name === 'viewer') { // 크게 보기: 화면을 덮는 고정 창(굴러갈 것 없음) — [도면팀에 수정 요청] · 창 안 넘치는 목록 칸의 단추
    const view = new W.El('div', { role: 'dialog' }, [0, 0, 1280, 720], W.body, 'view');
    view.css = { position: 'fixed' };
    out.els.req = btn('req', [400, 10, 600, 62], { 'data-pp-note-req': '' }, view);
    const list = new W.El('div', {}, [0, 100, 1280, 400], view, 'list');
    list.css = { overflowY: 'auto' }; list.scrollHeight = 900; list.clientHeight = 300;
    out.els.inner = btn('inner', [400, 200, 600, 260], {}, list);
  } else if (name === 'revisit') { // 재시공 · AS 카드: 링크는 제 상자가 0(display: contents)이고 덮개가 카드 전체를 덮는다. 도면 링크는 그 위
    const rv = new W.El('div', { 'class': 'fph-wi' }, [20, 100, 420, 180], W.body, 'rvCard');
    out.els.go = new W.El('a', { href: '/erp/production/sheet/1', 'class': 'fph-rv__go' }, [0, 0, 0, 0], rv, 'go');
    out.els.goCover = new W.El('i', {}, [20, 100, 420, 180], out.els.go, 'goCover'); // ::after 자리 — 누르면 링크로 올라간다
    out.els.dw = new W.El('a', { href: '/files/1' }, [300, 110, 400, 130], rv, 'dw');
    ['go', 'dw'].forEach((n) => out.els[n].addEventListener('click', (e) => { e.preventDefault(); hit(n)(); }));
  } else { // 도면 카드 줄: 카드 그림(크게 보기) · [재단 시작] · 날짜 띠(링크)
    const card = new W.El('article', { 'data-pp-card': '' }, [20, 100, 300, 420], W.body, 'card');
    out.els.open = btn('open', [30, 110, 290, 258], { 'data-pp-open': '' }, card);
    out.els.take = btn('take', [30, 360, 172, 416], { 'data-pp-act': 'take' }, card);
    const strip = new W.El('nav', {}, [0, 0, 1280, 60], W.body);
    out.els.day = new W.El('a', { href: '?day=2', 'class': 'fph-sd' }, [100, 6, 180, 54], strip, 'day');
    out.els.day.addEventListener('click', (e) => { e.preventDefault(); hit('day')(); });
  }
  return out;
}

function run(c) {
  const W = makeWorld(c.search !== undefined ? c.search : want.search);
  const S = scene(W, c.scene);
  if (want.load) {
    const ctx = vm.createContext({ window: W.win, document: W.doc, performance: W.win.performance, console });
    const src = fs.readFileSync(path.join(root, 'static/js/production/foms-production-stylus-tap.js'), 'utf8');
    vm.runInContext(src, ctx, { filename: 'foms-production-stylus-tap.js' });
  }
  const el = S.els[c.target];
  const r = el.getBoundingClientRect();
  const p0 = c.at ? c.at : [(r.left + r.right) / 2, (r.top + r.bottom) / 2];
  const j = c.jitter || 0;
  const pts = [[p0[0] + j * 0.5, p0[1] + j * 0.5], [p0[0] + j, p0[1]], [p0[0] + j * 0.7, p0[1] + j * 0.7]];
  const tgt = W.doc.elementFromPoint(p0[0], p0[1]); // 펜 · 손가락은 터치 길 — 뒤 사건도 처음 대상(implicit capture)
  const way = c.way || 'pen';
  const base = { pointerId: 7, pointerType: way, isPrimary: true, button: 0, buttons: 1, pressure: 0.5 };
  // 공장 태블릿 펜 꼴(11-29 진단 사진): c.down = 누름 필압 · c.float = 누르기 전 뜬 채(약한 필압) 온 누름 자리 [dx, dy] · c.drift = 뗀 뒤 약한 필압(0.01)으로 멀어지는 거리
  const d0 = c.float ? [p0[0] + c.float[0], p0[1] + c.float[1]] : p0;
  W.dispatch(c.float ? W.doc.elementFromPoint(d0[0], d0[1]) || tgt : tgt, 'pointerdown', Object.assign({ clientX: d0[0], clientY: d0[1] }, base, c.float ? { pressure: 0.02 } : c.down ? { pressure: c.down } : {}));
  // c.slop = 끌기가 되는 자리(목록 줄 · 보기 칸 단추). 크로뮴 차례 그대로: touchstart 를 막으면 끌기가 아예 없고(12-23 펜 스크롤 안 됨),
  // 아니면 SLOP px 넘은 뒤 첫 '안 막힌' touchmove 에서 브라우저가 끌기로 가져간다(pointercancel, 그 뒤 pointermove 없음)
  const SLOP = 4;
  const touch = (type, p) => W.dispatch(tgt, type, { cancelable: true, changedTouches: [{ clientX: p[0], clientY: p[1], touchType: way === 'pen' ? 'stylus' : 'direct' }], touches: [] });
  const startBlocked = touch('touchstart', d0).defaultPrevented;
  let taken = false;
  const drag = (p) => {
    if (!c.slop || taken || startBlocked || Math.hypot(p[0] - d0[0], p[1] - d0[1]) <= SLOP || touch('touchmove', p).defaultPrevented) { return; }
    taken = true;
    W.dispatch(tgt, 'pointercancel', Object.assign({ clientX: p[0], clientY: p[1] }, base, { buttons: 0 }));
  };
  // c.hover = 뜬 채(약한 필압) 단추 쪽으로 다가오는 움직임 — 눌리기 전부터 '닿음'으로 온다
  (c.hover || []).forEach((h) => { const p = [p0[0] + h[0], p0[1] + h[1]]; if (!taken) { W.tick(8); W.dispatch(tgt, 'pointermove', Object.assign({ clientX: p[0], clientY: p[1] }, base, { pressure: 0.02 })); drag(p); } });
  if (c.down) { base.pressure = c.down; }
  const dur = c.dur || 80;
  if (c.palm) { const pl = S.els.img || W.body; W.dispatch(pl, 'pointerdown', { clientX: 600, clientY: 500, pointerId: 9, pointerType: 'touch', isPrimary: false, button: 0, buttons: 1 }); } // 손날
  pts.forEach((p, i) => {
    W.tick(dur / (pts.length + 1));
    const zero = c.pressure0 && i === pts.length - 1;
    if (taken) { return; }
    W.dispatch(way === 'mouse' ? W.doc.elementFromPoint(p[0], p[1]) : tgt, 'pointermove', Object.assign({ clientX: p[0], clientY: p[1] }, base, zero ? { pressure: 0 } : {}));
    drag(p);
  });
  W.tick(dur / (pts.length + 1));
  if (c.drift) { for (let i = 1; i <= 6; i += 1) { W.tick(8); const q = [p0[0] + c.drift * i / 6, p0[1] + c.drift * i / 12]; pts.push(q); if (!taken) { W.dispatch(tgt, 'pointermove', Object.assign({ clientX: q[0], clientY: q[1] }, base, { pressure: 0.01 })); drag(q); } } }
  const last = pts[pts.length - 1];
  const fired1 = Object.assign({}, S.fired);
  if (taken) {
    W.dispatch(tgt, 'touchend', { changedTouches: [{ clientX: last[0], clientY: last[1] }], touches: [] });
  } else if (c.cancel) {
    W.dispatch(tgt, 'pointercancel', Object.assign({ clientX: last[0], clientY: last[1] }, base, { buttons: 0 }));
    W.dispatch(tgt, 'touchend', { changedTouches: [{ clientX: last[0], clientY: last[1] }], touches: [] });
  } else {
    W.dispatch(way === 'mouse' ? W.doc.elementFromPoint(last[0], last[1]) : tgt, 'pointerup', Object.assign({ clientX: last[0], clientY: last[1] }, base, { buttons: 0, pressure: 0 }));
  }
  if (c.click) { W.tick(4); W.dispatch(tgt, 'click', { clientX: p0[0], clientY: p0[1] }); } // 브라우저 click(GestureTap) — 뗀 뒤
  if (c.after) { // 바로 뒤 손가락으로 다른 단추(브라우저 click 옴) — 막히면 안 된다
    const o = S.els[c.after]; const q = o.getBoundingClientRect(); const at = [(q.left + q.right) / 2, (q.top + q.bottom) / 2];
    W.tick(100);
    W.dispatch(o, 'pointerdown', { clientX: at[0], clientY: at[1], pointerId: 11, pointerType: 'touch', isPrimary: true, button: 0, buttons: 1 });
    W.dispatch(o, 'pointerup', { clientX: at[0], clientY: at[1], pointerId: 11, pointerType: 'touch', isPrimary: true, button: 0, buttons: 0 });
    W.dispatch(o, 'click', { clientX: at[0], clientY: at[1] });
  }
  const stat = W.win.FomsPenTapStat;
  return { name: c.name, scrolled: taken, fired: S.fired, before_up: fired1, strokes: S.strokes, line: stat ? stat.line() : null, counts: stat ? stat.counts() : null,
    pressed: el.classList.set.has('is-pen-down') };
}

process.stdout.write(JSON.stringify({ out: want.cases.map(run) }));
