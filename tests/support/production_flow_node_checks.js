// 생산 새 흐름(설계서 2026-11-28-production-my-steps-flow §3-2 · §3-4 · §3-6) — 서버가 그린 진짜 화면(argv[2]) 위에서 판 JS 아홉
// (viewer → claim → modal → cancel → crew → give → parts → sync → flow, 페이지와 같은 차례)을 Node 로 돌린다.
// tests/domains/test_production_flow_screen.py 가 부른다. want = argv[3] 파일(JSON) {href, posts: [서버 답…], gets: [{match, json | html, header}…], steps}.
// GET 은 want.gets 에서 주소에 match 글이 든 첫 답을 꺼내 준다(없으면 실패 — 부르지 말아야 할 받기를 잡는다). 서버 답은 파이썬이 진짜로 받은 것.
// steps: {do:'click', key, act, part?} 카드 단추 · {do:'run'} 확인 창 실행 · {do:'modal'} 창 모습 · {do:'close'} · {do:'card', key, part?} 카드 모습 ·
//   {do:'day', key} '내 공정' 띠 줄 누름 · {do:'screen'} 보이는 카드 · 묶음 · 숫자 · {do:'sync'} 30초 받아 오기 한 번 · {do:'settle'} 미뤄 둔 일 · 받기 끝내기 ·
//   {do:'colors'} 엣지 "같은 색 N장" 글(want.fresh 와 같이) · {do:'window'} 창 모습에 뒤 판 막힘 · 목록 · 잠금 · 초점 자리까지 ·
//   {do:'tab', at:'first'|'last', back?} 창 안 첫(끝) 단추에서 Tab(back 이면 Shift+Tab) · {do:'why', key} 막힌 칸을 눌러 까닭 말풍선.
// want.hold(ms)면 그보다 긴 미룬 일(알림 6초 숨김 등)은 settle 이 돌리지 않고 {do:'later'} 때 돌린다. want.observe 면 MutationObserver 를
// 흉내 낸다 — 묶인 콜백을 settle 마다 한 번씩 부른다(콜백은 지금 DOM 을 다시 보는 판정이라 자주 불러도 뜻이 같다, 2026-12-01 답 97).
// want.twice 면 셸이 화면 조각을 다시 끼울 때처럼 판 JS 를 한 번 더 싣는다 — 결과의 bound = 실을 때마다 센 [누름 · 시계] 수.
// 결과는 stdout JSON {out, calls, left, bound}.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const { fakeDom } = require('./production_fake_dom.js');

const root = path.resolve(__dirname, '..', '..');
const html = fs.readFileSync(process.argv[2], 'utf8');
const want = JSON.parse(fs.readFileSync(process.argv[3], 'utf8')); // 화면 HTML 이 든 답이 길어 파일로
const D = fakeDom();
// 가짜 DOM 은 조합자가 없다 — 판 JS 가 쓰는 자손 고르기만 더한다(production_multi_holder_node_checks.js 와 같은 꼴)
function parts(sel) { return sel.trim().match(/(?:[^\s"'[\]]+|\[[^\]]*\])+/g) || []; }
function under(n, scope) { for (let p = n.parentNode; p; p = p.parentNode) { if (p === scope) { return true; } } return false; }
const NOT = /:not\(([^)]*)\)/g; // 가짜 DOM 은 :not(…) 도 모른다 — 떼어 내어 따로 본다
function hits(n, sel) { return n.matches(sel.replace(NOT, '') || '*') && !(sel.match(NOT) || []).some((s) => n.matches(s.slice(5, -1))); }
function matchDesc(n, list) {
  if (!hits(n, list[list.length - 1])) { return false; }
  let i = list.length - 2;
  for (let p = n.parentNode; p && p.tag && i >= 0; p = p.parentNode) { if (hits(p, list[i])) { i -= 1; } }
  return i < 0;
}
function all(scope, sel) {
  const out = [];
  (function walk(node) { node.children.forEach((c) => { if (c.tag) { out.push(c); walk(c); } }); })(scope);
  const groups = sel.split(',').map(parts);
  return out.filter((n) => under(n, scope) && groups.some((g) => matchDesc(n, g)));
}
function deep(n) {
  if (!n || !n.tag || n.__deep) { return n; }
  n.__deep = true;
  n.querySelectorAll = (sel) => all(n, sel);
  n.querySelector = (sel) => all(n, sel)[0] || null;
  const add = n.appendChild.bind(n);
  n.appendChild = (c) => {
    if (n.text) { n.children.unshift({ tag: null, children: [], parentNode: n, textContent: n.text }); n.text = null; }
    add(c); deep(c); (c.children || []).forEach(deep); return c;
  };
  const ins = n.insertBefore.bind(n);
  n.insertBefore = (c, ref) => { ins(c, ref); deep(c); return c; };
  const rep = n.replaceChild.bind(n);
  n.replaceChild = (c, old) => { if (c.parentNode) { c.parentNode.removeChild(c); } rep(c, old); deep(c); return old; };
  const setInner = Object.getOwnPropertyDescriptor(n, 'innerHTML');
  Object.defineProperty(n, 'innerHTML', { set(v) { setInner.set.call(n, v); n.children.forEach(deep); }, configurable: true });
  Object.defineProperty(n, 'offsetParent', { get: () => (hiddenUp(n) || n.closest('.fpf-off') ? null : body), configurable: true });
  n.children.forEach(deep);
  return n;
}
const body = deep(D.parse(html));
const calls = [];
const posts = (want.posts || []).slice();
const gets = (want.gets || []).slice();
const docListeners = {};
let clocks = 0;
const timers = [];
const document = {
  body, visibilityState: 'visible',
  get activeElement() { return D.focused[D.focused.length - 1] || body; },
  querySelector: (s) => body.querySelector(s), querySelectorAll: (s) => body.querySelectorAll(s),
  createElement: (t) => deep(D.makeEl(t.toLowerCase())),
  createTextNode: (t) => ({ tag: null, children: [], parentNode: null, textContent: String(t) }),
  addEventListener(t, f) { (docListeners[t] = docListeners[t] || []).push(f); },
  dispatchEvent(ev) { (docListeners[ev.type] || []).forEach((f) => f(ev)); return true; },
  contains: (n) => body.contains(n),
};
const ctx = {
  console, JSON, Promise, Date, Math, Object, Array, String, Number, Boolean, Error, RegExp, isNaN, URL, document,
  navigator: { onLine: true },
  location: { href: 'http://localhost' + (want.href || '/erp/production/home'), origin: 'http://localhost' },
  CustomEvent: function CustomEvent(type, init) { this.type = type; this.detail = (init || {}).detail; },
  setTimeout: (f, ms) => { timers.push({ f, ms }); return timers.length; }, clearTimeout: () => {},
  setInterval: () => { clocks += 1; return clocks; },
  fetch: (url, opts) => {
    const isGet = !opts || !opts.method || opts.method === 'GET';
    calls.push({ url: String(url), method: isGet ? 'GET' : opts.method, body: isGet ? null : JSON.parse(opts.body) });
    if (!isGet) {
      const next = posts.shift();
      const status = next && next.__status ? next.__status : 200;
      const data = next && next.__status ? next.body : next;
      return Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(data || { success: true, data: {} }) });
    }
    const i = gets.findIndex((g) => String(url).indexOf(g.match) >= 0);
    if (i < 0) { return Promise.reject(new Error('unexpected GET ' + url)); }
    const g = gets.splice(i, 1)[0];
    const head = g.header || {};
    return Promise.resolve({ ok: true, status: 200, headers: { get: (k) => head[k] || null },
      json: () => Promise.resolve(g.json), text: () => Promise.resolve(g.html) });
  },
};
ctx.window = ctx;
const observers = new Set();
function FakeObserver(cb) { this.cb = cb; }
FakeObserver.prototype.observe = function () { observers.add(this); };
FakeObserver.prototype.disconnect = function () { observers.delete(this); };
if (want.observe) { ctx.MutationObserver = FakeObserver; }
const waiting = []; // want.hold 보다 긴 미룬 일 — {do:'later'} 때
vm.createContext(ctx);
// finish · near(2026-11-29 UI 평가 D14 · D7)는 화면과 같은 차례(give 뒤 · parts 앞) — 옛 코드(파일 없음)로 시험을 돌릴 때는 건너뛴다
// want.fresh 면 parts-fresh.js 도(화면과 같은 차례 — sync 뒤 · flow 앞, 엣지 "같은 색 N장" 다시 세기 2026-12-02). 그 밖 시험은 지금 그대로
const NAMES = ['viewer', 'claim', 'modal', 'cancel', 'crew', 'give', 'finish', 'near', '', 'sync', ...(want.fresh ? ['fresh'] : [])];
function load() {
  NAMES.map((n) => 'parts' + (n ? '-' + n : '')).concat('flow').forEach((n) => {
    const f = path.join(root, 'static/js/production/foms-production-' + n + '.js');
    if ((n === 'parts-finish' || n === 'parts-near') && !fs.existsSync(f)) { return; }
    vm.runInContext(fs.readFileSync(f, 'utf8'), ctx, { filename: f });
  });
  const count = (map) => Object.keys(map).reduce((sum, type) => sum + map[type].length, 0);
  return [[body].concat(body.querySelectorAll('*')).reduce((sum, el) => sum + count(el.listeners), count(docListeners)), clocks];
}
const bound = [load()];
if (want.twice) { bound.push(load()); }

const modal = () => body.querySelector('[data-pp-modal]');
const click = (el) => D.dispatch(el, 'click');
const tick = () => new Promise((r) => setImmediate(r));
function runTimers() { timers.splice(0).forEach((t) => (want.hold && t.ms >= want.hold ? waiting.push(t) : t.f())); }
function observe() { Array.from(observers).forEach((o) => o.cb([], o)); }
async function settle() { for (let i = 0; i < 6; i += 1) { await tick(); runTimers(); await tick(); observe(); } }
const text = (n) => (n ? n.textContent.replace(/\s+/g, ' ').trim() : '');
function cardOf(key, part) {
  return body.querySelectorAll('[data-pp-card]').find((c) => c.getAttribute('data-key') === key && (!part || c.getAttribute('data-part') === part));
}
function cardState(c) {
  if (!c) { return null; }
  return { key: c.getAttribute('data-key'), part: c.getAttribute('data-part'), state: c.getAttribute('data-state'),
    picked_me: c.getAttribute('data-picked-me'), cls: c.getAttribute('class'),
    others: c.querySelectorAll('[data-pp-other]').map((s) => s.getAttribute('data-pp-other') + ':' + s.getAttribute('class')),
    acts: c.querySelectorAll('[data-pp-actbox] [data-pp-act]').map((b) => [b.getAttribute('data-pp-act'), text(b)]),
    text: text(c.querySelector('[data-pp-actbox]')) };
}
function hiddenUp(n) { for (let p = n; p && p.tag; p = p.parentNode) { if (p.hidden) { return true; } } return false; }
function screen() {
  const visible = body.querySelectorAll('[data-pp-card]').filter((c) => !hiddenUp(c) && !c.classList.contains('fpf-off'));
  const done = body.querySelector('[data-flow-done]');
  const count = (k) => { const s = body.querySelector('[data-flow-count="' + k + '"]'); return s ? { text: text(s), hidden: s.hidden } : null; };
  const empty = body.querySelector('[data-flow-empty]') || body.querySelector('[data-pp-empty]');
  const allChip = body.querySelector('[data-pp-count="left"], [data-pp-count="all"]'); // 파트 계정 '남은 도면'(left — 2026-12-01 답 100) · 그 밖 '전체 도면'
  return {
    cards: visible.filter((c) => !(done && done.contains(c))).map((c) => c.getAttribute('data-key') + (c.getAttribute('data-part') ? '@' + c.getAttribute('data-part') : '')),
    done: done ? visible.filter((c) => done.contains(c)).map((c) => c.getAttribute('data-key')) : null,
    groups: body.querySelectorAll('[data-flow-group="day"], [data-flow-group="order"]').filter((g) => !g.hidden).map((g) => text(g.querySelector('h3, h4'))),
    done_n: text(body.querySelector('[data-flow-done-n]')),
    pressed: body.querySelectorAll('[data-flow-day]').filter((b) => b.getAttribute('aria-pressed') === 'true').map((b) => b.getAttribute('data-flow-day')),
    mine: count('mine'), crew: count('crew'), all_chip: allChip ? text(allChip) : null,
    empty: empty ? { text: text(empty), hidden: empty.hidden } : null,
    status: text(body.querySelector('[data-foms-home-status]')),
    status_cls: (body.querySelector('[data-foms-home-status]') || { getAttribute: () => null }).getAttribute('class'),
    day_pane: (body.querySelector('[data-foms-home-daypane]') || { getAttribute: () => null }).getAttribute('data-foms-home-daypane'),
  };
}
function modalState() {
  const m = modal();
  if (!m) { return null; } // 읽기만 하는 판에는 확인 창이 없다
  const q = (s) => m.querySelector(s);
  const label = m.querySelector('.foms-prod-change-modal__alert-label');
  return { hidden: m.hidden, title: text(q('[data-pp-modal-title]')), line: label ? text(label) : '',
    run: text(q('.foms-prod-change-modal__foot [data-pp-modal-run]')) };
}
/** 지금 초점 — [자리(창이면 'window', 카드면 그 도면 key, 그 밖은 ''), 단추 글]. */
function focusAt() {
  const at = document.activeElement;
  const card = at.closest('[data-pp-card]');
  return [modal().contains(at) ? 'window' : card ? card.getAttribute('data-key') : at.closest('[data-pp-view]') ? 'filter' : '',
    at === body ? '' : text(at)];
}
function windowState() {
  const m = modal();
  const behind = m.parentNode.children.filter((n) => n.tag && n !== m);
  return Object.assign(modalState(), { focus: focusAt(), list_hidden: m.querySelector('[data-pp-modal-list]').hidden,
    behind: behind.every((n) => n.inert === true) ? 'inert' : behind.some((n) => n.inert === true) ? 'some' : 'free',
    locked: m.querySelector('.foms-prod-change-modal__foot [data-pp-modal-run]').getAttribute('aria-disabled') === 'true' });
}
/** 카드 말풍선에 보이는 글 — 닫혀 있으면 빈 글. */
function bubble(card) { const b = card && card.querySelector('.pp-why'); return b && !b.hidden ? text(b) : ''; }

(async () => {
  const out = [];
  await settle(); // 처음 숫자 받기(숫자 없이 그린 탭)
  for (const s of want.steps) {
    if (s.do === 'click') {
      const card = cardOf(s.key, s.part);
      const btn = card && card.querySelector('[data-pp-actbox] [data-pp-act="' + s.act + '"]');
      if (!btn) { throw new Error('no button ' + s.act + ' on ' + s.key); }
      click(btn);
      await tick();
      out.push({ do: 'click', modal: modalState() });
    } else if (s.do === 'run') {
      const before = calls.length;
      click(modal().querySelector('.foms-prod-change-modal__foot [data-pp-modal-run]'));
      await settle();
      out.push({ do: 'run', sent: calls.length - before, modal: modalState(), screen: screen() });
    } else if (s.do === 'close') {
      click(modal().querySelector('[data-pp-modal-close]'));
      await settle();
      out.push({ do: 'close', screen: screen() });
    } else if (s.do === 'modal') {
      out.push({ do: 'modal', modal: modalState() });
    } else if (s.do === 'window') {
      out.push({ do: 'window', window: windowState() });
    } else if (s.do === 'tab') {
      const list = modal().querySelectorAll('button, a[href]').filter((n) => !n.disabled && n.offsetParent !== null);
      list[s.at === 'last' ? list.length - 1 : 0].focus();
      const from = focusAt();
      const ev = D.dispatch(document.activeElement, 'keydown', { key: 'Tab', shiftKey: !!s.back });
      out.push({ do: 'tab', from, to: focusAt(), kept: ev.defaultPrevented });
    } else if (s.do === 'why') {
      click(cardOf(s.key).querySelector('[data-pp-why]'));
      out.push({ do: 'why', why: bubble(cardOf(s.key)) });
    } else if (s.do === 'card') {
      out.push({ do: 'card', card: cardState(cardOf(s.key, s.part)), why: bubble(cardOf(s.key, s.part)) });
    } else if (s.do === 'day') {
      click(body.querySelector('[data-flow-day="' + s.key + '"]'));
      out.push({ do: 'day', screen: screen() });
    } else if (s.do === 'screen') {
      out.push({ do: 'screen', screen: screen() });
    } else if (s.do === 'sync') {
      ctx.__FOMS_PROD_PARTS_BOUND.syncTick();
      await settle();
      out.push({ do: 'sync', screen: screen() });
    } else if (s.do === 'settle') {
      await settle();
      out.push({ do: 'settle', screen: screen() });
    } else if (s.do === 'colors') { // 엣지 "같은 색 N장"(2026-12-02 답 227) — 판에 선 카드마다 [key, 보이는 글(숨었으면 빈 글)]
      out.push({ do: 'colors', colors: body.querySelectorAll('[data-pp-card]').map((c) => {
        const n = c.querySelector('[data-pp-colorn]');
        return [c.getAttribute('data-key'), n && !n.hidden ? text(n) : ''];
      }) });
    } else if (s.do === 'later') { // want.hold 로 붙잡아 둔 긴 미룬 일(6초 숨김 등)을 지금 돌린다
      waiting.splice(0).forEach((t) => t.f());
      await settle();
      out.push({ do: 'later', screen: screen() });
    }
  }
  process.stdout.write(JSON.stringify({ out, calls, left: gets.map((g) => g.match), bound }));
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
