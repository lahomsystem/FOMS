// 생산 첫 화면 끊김 · 오류 글(UI 평가 D1 · D2, 2026-11-29) — 서버가 그린 진짜 첫 화면(argv[2], 파트 계정 태블릿 날짜 탭) 위에서 Node 로.
// tests/domains/test_production_ui_review_1129_sheet.py 가 부른다. want = argv[3] {offline, server}.
// D1: 끊기면(navigator.onLine = false + 창 'offline') 머리 줄 '방금 받음' 자리에 받은 시각 "HH:MM에 받음"(빨간 띠 '…에 받은 것'과 같은 시각),
//     다시 이어지면 '방금 받음'.
// D2: 날 장 받기 — 서버가 500 으로 답함 = 오류 글 · 받기 전 실패(fetch 거절) = 끊김 글 · 다른 날 머리글(서버는 답함) = 오류 글.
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
const T0 = Date.now() - 5000; // 5초 전에 받은 화면
const pad = (v) => ('0' + v).slice(-2);
const HM = pad(new Date(T0).getHours()) + ':' + pad(new Date(T0).getMinutes());
const location = { href: 'http://127.0.0.1/erp/production/home', origin: 'http://127.0.0.1', pathname: '/erp/production/home', search: '' };
const ctx = {
  console, URL, JSON, Promise, Date, Math, Object, Array, String, Number, Boolean, RegExp, Error, TypeError, Set, Map, setTimeout, clearTimeout,
  AbortController, CustomEvent: function CustomEvent(t, o) { this.type = t; this.detail = (o || {}).detail; },
  location,
  performance: { timeOrigin: T0 },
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
  fetch: (url, opts) => new Promise((resolve, reject) => { pending.push({ url, signal: opts.signal, resolve, reject }); }),
};
ctx.window = ctx;
vm.createContext(ctx);
for (const rel of ['static/js/production/foms-production-home-days.js', 'static/js/production/foms-production-home.js']) {
  vm.runInContext(fs.readFileSync(path.join(root, rel), 'utf8'), ctx, { filename: rel });
}
const flush = async () => { for (let i = 0; i < 6; i += 1) { await new Promise((r) => setImmediate(r)); } };
const $ = (s) => body.querySelector(s);
const fire = (t) => (win[t] || []).forEach((f) => f({ type: t }));
const home = $('[data-foms-prod-home]');
const sync = () => $('[data-foms-home-sync]').textContent;
const err = () => { const e = $('[data-foms-home-dayerr]'); return e.hidden ? null : e.textContent; };
const res = (status, day) => ({ ok: status >= 200 && status < 300, status, headers: { get: (h) => (h === 'X-FOMS-HOME-DAY' ? day : null) },
  text: () => Promise.resolve('') });

(async () => {
  const out = { hm: HM };
  // ── D1 ──
  out.online = sync();
  assert.strictEqual(out.online, '방금 받음');
  ctx.navigator.onLine = false;
  fire('offline');
  out.offline = sync();
  out.band = $('[data-foms-home-sync-at]').textContent;
  assert.ok(home.classList.contains('is-offline'), '끊김 띠');
  assert.strictEqual(out.band, HM, '빨간 띠 시각');
  assert.strictEqual(out.offline, HM + '에 받음', "끊김이면 '방금 받음' 자리에 받은 시각");
  ctx.navigator.onLine = true;
  fire('online');
  out.back = sync();
  assert.strictEqual(out.back, '방금 받음', '다시 이어지면 지금 글');
  assert.ok(!home.classList.contains('is-offline'));
  // ── D2 ──
  const days = body.querySelectorAll('[data-foms-home-daybtn]').filter((b) => !b.classList.contains('is-on'));
  assert.ok(days.length >= 3, '고르지 않은 날 단추 셋 이상: ' + days.length);
  D.dispatch(days[0], 'click');
  assert.strictEqual(pending.length, 1, '그 날 장 받기');
  assert.ok(pending[0].url.includes('view=day'), pending[0].url);
  pending[0].resolve(res(500, null));
  await flush();
  out.server500 = err();
  assert.strictEqual(out.server500, want.server, '서버 오류(500) = 오류 글');
  D.dispatch(days[1], 'click');
  pending[1].reject(new TypeError('Failed to fetch'));
  await flush();
  out.network = err();
  assert.strictEqual(out.network, want.offline, '받기 전 실패 = 끊김 글');
  D.dispatch(days[2], 'click');
  pending[2].resolve(res(200, '1999-01-01'));
  await flush();
  out.wrongDay = err();
  assert.strictEqual(out.wrongDay, want.server, '서버는 답했는데 다른 날 = 오류 글');
  ctx.navigator.onLine = false; // 끊긴 채 받은 답(브라우저 캐시 등)은 끊김 글
  D.dispatch(days[0], 'click');
  pending[3].resolve(res(503, null));
  await flush();
  out.offlineAnswered = err();
  assert.strictEqual(out.offlineAnswered, want.offline, '끊김 표시 중이면 끊김 글');
  process.stdout.write(JSON.stringify(out) + '\nOK\n');
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
