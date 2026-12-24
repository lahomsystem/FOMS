// 작업 시트 [완료 취소]의 도면 고르기(사장님 2026-12-10 "골라서 취소") — 서버가 그린 진짜 화면(argv[2]) 위에서 Node 로.
// tests/domains/test_production_rework_pick_screen_1128.py 가 부른다. want = argv[3] {mode, scripts, order_id, …}.
// · pick  (도면 2장 이상) {key, undo: [제목, 단추, 안내], rework: [제목, 단추, 안내], done}: [완료 취소] → 고르기 창(글 셋이 바뀐다 · 요청 0)
//     → 닫고 [수정 제작]을 열면 제 글로 돌아와 있다 → 골라서 [완료 취소] → 사유 창 없이 고른 것만 POST 한 번 → 다시 받은 화면에 한 줄.
// · plain (1장 · 도면 없음) {ask}: 고르기 창 없이 지금 묻기 창 → POST 한 번(몸 비움).
// · nobox (고르기 스크립트를 못 받은 화면) {title}: [수정 제작]이 바로 사유 창을 연다.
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
const calls = { fetch: [], confirm: [], alert: [], reload: 0 };
const store = {};
let reply = null;
const ctx = {
  console, URL, JSON, Promise, Date, Math, Object, Array, String, Number, Boolean, RegExp, Error, Set, Map, setTimeout, clearTimeout,
  location: { href: 'http://127.0.0.1/erp/production', origin: 'http://127.0.0.1', pathname: '/erp/production', search: '', replace() {}, assign() {},
    reload() { calls.reload += 1; } },
  navigator: { onLine: true },
  document: {
    body, readyState: 'complete', referrer: '',
    querySelector: (s) => body.querySelector(s), querySelectorAll: (s) => body.querySelectorAll(s),
    getElementById: (id) => body.querySelector('#' + id), createElement: (t) => D.makeEl(t.toLowerCase()),
    addEventListener(t, f) { (D.docListeners[t] = D.docListeners[t] || []).push(f); },
    removeEventListener() {}, contains: (n) => body.contains(n), dispatchEvent() { return true; },
  },
  history: { state: null, replaceState() {} },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  sessionStorage: { getItem: (k) => (k in store ? store[k] : null), setItem(k, v) { store[k] = String(v); }, removeItem(k) { delete store[k]; } },
  matchMedia: () => ({ matches: false, addEventListener() {}, addListener() {} }),
  getComputedStyle: () => ({ getPropertyValue: () => '' }),
  CustomEvent: function CustomEvent(t, o) { this.type = t; this.detail = (o || {}).detail; },
  confirm: (msg) => { calls.confirm.push(msg); return true; },
  alert: (msg) => { calls.alert.push(msg); },
  fetch: (url, opts) => {
    calls.fetch.push({ url, method: opts && opts.method, body: opts && opts.body ? JSON.parse(opts.body) : null });
    return new Promise((resolve) => { reply = resolve; });
  },
};
ctx.window = ctx;
ctx.addEventListener = () => {};
vm.createContext(ctx);
const load = (rel) => vm.runInContext(fs.readFileSync(path.join(root, rel), 'utf8'), ctx, { filename: rel });
want.scripts.forEach(load);

const flush = () => new Promise((r) => setImmediate(r));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const $ = (s) => body.querySelector(s);
const click = (el) => D.dispatch(el, 'click');
const button = (action) => $('[data-tablet-sheet-action="' + action + '"][data-order-id="' + want.order_id + '"]');
const url = (tail) => '/api/orders/' + want.order_id + '/production/' + tail;
const box = $('[data-foms-rework-pick]');
const reason = $('[data-foms-reason-sheet]');
const words = () => ['#foms-rework-pick-title', '[data-foms-rework-next]', '[data-foms-rework-hint]']
  .map((s) => box.querySelector(s).textContent.trim());

async function pickFlow() {
  const row = () => box.querySelectorAll('[data-foms-rework-item]').find((r) => r.getAttribute('data-foms-rework-item') === want.key);
  const next = box.querySelector('[data-foms-rework-next]');
  const close = box.querySelector('[data-foms-rework-close].foms-btn');
  click(button('production-uncomplete'));
  assert.ok(!box.hidden && reason.hidden, '[완료 취소]는 도면 고르기 창을 연다');
  assert.deepStrictEqual(words(), want.undo);
  assert.strictEqual(next.disabled, true, '0개면 잠김');
  await sleep(450);
  click(row());
  assert.strictEqual(next.disabled, false);
  assert.strictEqual(box.querySelector('[data-foms-rework-hint]').hidden, false, '완료 취소 창은 안내 줄을 늘 보인다');
  click(close);
  assert.ok(box.hidden);
  click(button('production-rework'));
  assert.deepStrictEqual(words(), want.rework, '같은 창을 [수정 제작]으로 열면 제 글');
  await sleep(450);
  click(close);
  click(button('production-uncomplete'));
  await sleep(450);
  assert.strictEqual(row().getAttribute('aria-pressed'), 'false', '다시 열면 고른 것이 비어 있다');
  assert.strictEqual(calls.fetch.length, 0, '고르는 동안 요청 0');
  click(row());
  click(next);
  assert.ok(box.hidden && reason.hidden, '사유는 묻지 않는다');
  await flush();
  assert.deepStrictEqual(calls.fetch, [{ url: url('uncomplete'), method: 'POST', body: { keys: [want.key] } }]);
  reply({ ok: true, status: 200, json: () => Promise.resolve({ success: true, message: '서버 글' }) });
  for (let i = 0; i < 6; i += 1) { await flush(); }
  assert.strictEqual(calls.reload, 1);
  load(want.scripts.find((s) => /sheet-rework\.js$/.test(s))); // 다시 받은 화면
  assert.strictEqual($('[data-foms-sheet-status]').textContent, want.done);
  assert.deepStrictEqual([calls.confirm.length, calls.alert.length], [0, 0], '기본 창 0');
}

async function plainFlow() {
  click(button('production-uncomplete'));
  assert.ok(!box || box.hidden, '한 장 · 도면 없는 주문은 고를 것이 없다');
  assert.deepStrictEqual(calls.confirm, [want.ask]);
  await flush();
  assert.deepStrictEqual(calls.fetch, [{ url: url('uncomplete'), method: 'POST', body: {} }]);
}

async function noboxFlow() {
  click(button('production-rework'));
  assert.ok(!reason.hidden, '사유 창이 바로 뜬다');
  assert.strictEqual(reason.querySelector('[data-foms-reason-title]').textContent, want.title);
  assert.strictEqual(calls.fetch.length, 0);
}

(async () => {
  await { pick: pickFlow, plain: plainFlow, nobox: noboxFlow }[want.mode]();
  console.log('OK');
  process.exit(0);
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
