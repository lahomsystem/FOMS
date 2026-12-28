// 날짜 줄 [그 외 n건] 펼치기(사장님 2026-12-01 "누르면 바뀐 것이 펼쳐지게") — 서버가 그린 진짜 첫 화면(argv[2]) 위에서 Node 로.
// tests/domains/test_production_change_more_1201.py 가 부른다. want = argv[3]
//   {id, lines, more, control, fetch?: {key, path, id, lines, more}}.
// ① 바뀐 것 셋인 줄: 나머지 두 줄은 숨은 채 실려 있다 → 단추를 누르면 그 줄 안에서 보이고(aria-expanded true) 이동은 막힌다(태블릿 줄 =
//   작업 시트 링크) → 다시 누르면 접힌다. 누르는 동안 요청 0(확인 처리 아님).
// ② 대조군: 바뀐 것 하나인 줄은 단추 · 숨은 줄이 없다.
// ③ 날 단추로 받은 날 장(조각 — foms-production-home-days.js)의 줄도 같은 위임으로 펼쳐진다(받은 장은 접힌 채로 온다).
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const { fakeDom } = require('./production_fake_dom.js');

const root = path.resolve(__dirname, '..', '..');
const want = JSON.parse(process.argv[3]);
const D = fakeDom();
const body = D.parse(fs.readFileSync(process.argv[2], 'utf8'));
(function deep(n) { if (n && n.tag) { n.style = { setProperty() {} }; n.offsetHeight = 0; n.children.forEach(deep); } })(body);
const pending = [];
const win = {};
const location = { href: 'http://127.0.0.1/erp/production/home', origin: 'http://127.0.0.1', pathname: '/erp/production/home', search: '' };
const ctx = {
  console, URL, JSON, Promise, Date, Math, Object, Array, String, Number, Boolean, RegExp, Error, TypeError, Set, Map, setTimeout, clearTimeout,
  AbortController, CustomEvent: function CustomEvent(t, o) { this.type = t; this.detail = (o || {}).detail; },
  location,
  performance: { timeOrigin: Date.now() },
  document: {
    body, readyState: 'complete', referrer: '',
    querySelector: (s) => body.querySelector(s), querySelectorAll: (s) => body.querySelectorAll(s),
    getElementById: () => null,
    createElement: (t) => D.makeEl(t.toLowerCase()),
    addEventListener(t, f) { (D.docListeners[t] = D.docListeners[t] || []).push(f); },
    removeEventListener() {}, contains: (n) => body.contains(n), dispatchEvent() { return true; },
  },
  history: { state: null, replaceState() {} },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  navigator: { onLine: true },
  scrollTo() {},
  setInterval() { return 0; },
  addEventListener(t, f) { (win[t] = win[t] || []).push(f); },
  fetch: (url, opts) => new Promise((resolve, reject) => { pending.push({ url, opts: opts || {}, resolve, reject }); }),
};
ctx.window = ctx;
vm.createContext(ctx);
for (const rel of ['static/js/production/foms-production-home-days.js', 'static/js/production/foms-production-home.js']) {
  vm.runInContext(fs.readFileSync(path.join(root, rel), 'utf8'), ctx, { filename: rel });
}
const flush = async () => { for (let i = 0; i < 6; i += 1) { await new Promise((r) => setImmediate(r)); } };
const rowOf = (id) => body.querySelectorAll('[data-foms-home-dayrow="' + id + '"]').filter((r) => {
  for (let n = r; n && n.tag; n = n.parentNode) { if (n.hidden) { return false; } }
  return true;
})[0];
const text = (n) => n.textContent.replace(/\s+/g, ' ').trim();

function checkRow(id, lines, more, label) {
  const row = rowOf(id);
  assert.ok(row, label + ': 줄 ' + id);
  const btn = row.querySelector('[data-foms-home-more]');
  const list = row.querySelector('[data-foms-home-more-list]');
  assert.ok(btn && list, label + ': 단추 · 숨은 줄');
  assert.strictEqual(btn.tag, 'button', label + ': 단추는 button');
  assert.strictEqual(btn.getAttribute('type'), 'button');
  assert.strictEqual(text(btn), more, label + ': 단추 글');
  assert.strictEqual(btn.getAttribute('aria-expanded'), 'false', label + ': 처음은 접힘');
  assert.ok(list.hidden, label + ': 나머지는 숨은 채 실림');
  assert.deepStrictEqual(list.children.map(text), lines, label + ': 숨은 줄 글');
  const before = pending.length;
  const ev = D.dispatch(btn, 'click');
  assert.ok(ev.defaultPrevented, label + ': 누름이 줄 링크 이동으로 안 넘어감');
  assert.strictEqual(btn.getAttribute('aria-expanded'), 'true', label + ': 펼침 표시');
  assert.ok(!list.hidden, label + ': 누르면 보임');
  const ev2 = D.dispatch(btn, 'click');
  assert.ok(ev2.defaultPrevented);
  assert.strictEqual(btn.getAttribute('aria-expanded'), 'false', label + ': 다시 누르면 접힘');
  assert.ok(list.hidden, label + ': 다시 누르면 숨음');
  D.dispatch(btn, 'click');
  assert.ok(!list.hidden, label + ': 또 누르면 다시 보임');
  assert.strictEqual(pending.length, before, label + ': 펼치기 · 접기는 요청 0(확인 처리 아님)');
  // 단추 안 글(글자 마디)을 눌러도 같은 단추 — 이름 같은 줄의 다른 곳은 링크 그대로(막지 않음)
  const name = row.querySelector('b');
  const ev3 = D.dispatch(name, 'click');
  assert.ok(!ev3.defaultPrevented, label + ': 줄의 다른 곳은 지금처럼 작업 시트로');
  return { button: text(btn), lines: list.children.map(text) };
}

(async () => {
  const out = {};
  out.row = checkRow(want.id, want.lines, want.more, '셋');
  const ctl = rowOf(want.control);
  assert.ok(ctl, '대조군 줄');
  assert.ok(!ctl.querySelector('[data-foms-home-more]') && !ctl.querySelector('[data-foms-home-more-list]'), '대조군: 바뀐 것 하나면 단추 없음');
  out.control = 'no-button';
  if (want.fetch) {
    const f = want.fetch;
    const btn = body.querySelectorAll('[data-foms-home-daybtn="' + f.key + '"]')[0];
    assert.ok(btn, '날 단추 ' + f.key);
    D.dispatch(btn, 'click');
    assert.strictEqual(pending.length, 1, '그 날 장 받기');
    assert.ok(pending[0].url.includes('view=day'), pending[0].url);
    const html = fs.readFileSync(f.path, 'utf8');
    pending[0].resolve({ ok: true, status: 200, headers: { get: (h) => (h === 'X-FOMS-HOME-DAY' ? f.key : null) }, text: () => Promise.resolve(html) });
    await flush();
    pending.length = 0;
    out.fetched = checkRow(f.id, f.lines, f.more, '받은 날 장');
  }
  process.stdout.write(JSON.stringify(out) + '\nOK\n');
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
