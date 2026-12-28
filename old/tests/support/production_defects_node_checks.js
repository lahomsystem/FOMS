// 생산 '불량' 탭 [처리했어요] · [처리 취소](foms-production-defects.js) — 다시 읽지 않고 그 자리에서 바뀌고, 실패하면 원래대로 + 상태 줄 글.
// tests/domains/test_production_defect_board_resolve.py 가 서버가 그린 진짜 화면(section)을 파일로 써서 넘긴다(argv[2]) — 서버 끝 칸과
// JS 가 그린 끝 칸이 같은 꼴인지 본다. 가짜 DOM = production_fake_dom.js. 이름은 지어낸 값(박반장 · 정관리 · 정하늘).
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const { fakeDom } = require('./production_fake_dom.js');

const root = path.resolve(__dirname, '..', '..');
const SRC = fs.readFileSync(path.join(root, 'static/js/production/foms-production-defects.js'), 'utf8');
const D = fakeDom();
const body = D.parse(fs.readFileSync(process.argv[2], 'utf8'));
const calls = [];
let answer = null; // 다음 요청의 답(함수 — 약속을 손으로 푼다)
const document = {
  body, readyState: 'complete', activeElement: null,
  querySelector: (s) => body.querySelector(s), querySelectorAll: (s) => body.querySelectorAll(s),
  createElement: (t) => D.makeEl(t.toLowerCase()), addEventListener(t, f) { (D.docListeners[t] = D.docListeners[t] || []).push(f); },
  removeEventListener() {}, contains: (n) => body.contains(n),
};
const ctx = {
  console, JSON, Promise, Date, Math, Object, Array, String, Number, Boolean, RegExp, Error, encodeURIComponent,
  document, setTimeout: () => 0, clearTimeout() {},
  fetch: (url, opts) => { calls.push({ url, method: opts.method, body: JSON.parse(opts.body) }); return new Promise((resolve, reject) => { answer = { resolve, reject }; }); },
};
ctx.window = ctx;
vm.createContext(ctx);
const run = () => vm.runInContext(SRC, ctx);
const flush = () => new Promise((r) => setImmediate(r));
const $ = (s) => body.querySelector(s);
const reply = (status, data) => answer.resolve({ ok: status < 400, status, json: () => Promise.resolve(data) });

function ser(n) {
  if (!n.tag) return n.textContent;
  const attrs = Object.keys(n.attrs).sort().map((k) => ` ${k}="${n.attrs[k]}"`).join('');
  return `<${n.tag}${attrs}>${n.text !== null ? n.text : n.children.map(ser).join('')}</${n.tag}>`;
}
const endOf = (row) => row.querySelector('.fdf-end');
const act = (row) => row.querySelector('[data-foms-defect-act]');
const rows = body.querySelectorAll('[data-foms-defect]');
const open = rows.find((r) => act(r) && act(r).getAttribute('data-foms-defect-act') === 'resolve');
const done = rows.find((r) => r.classList.contains('is-done'));
assert.ok(open && done, '처리 전 줄 · 처리된 줄이 서버 화면에 있다');
const OPEN_END = ser(endOf(open));
const DONE_END = ser(endOf(done));
const DONE_AT = done.querySelector('.fdf-ok').querySelector('small').textContent;
const status = $('[data-foms-home-status]');
const tab = () => body.querySelectorAll('.foms-prod-home__navtab').find((a) => a.textContent.indexOf('불량') === 0).querySelector('small').textContent;
const TAB = tab();
const url = (row) => `/api/orders/${row.getAttribute('data-order-id')}/production/defects/${row.getAttribute('data-foms-defect')}/resolve`;

(async () => {
  run();
  run(); // 셸 조각 교체로 다시 실행돼도 목록에 한 번만 묶인다
  // 1) [처리했어요] — 답 전에 바로 흐림 + 내 이름 + [처리 취소], 요청 한 번, 기다리는 동안 또 눌러도 요청 그대로
  D.dispatch(act(open), 'click');
  assert.deepStrictEqual(calls, [{ url: url(open), method: 'POST', body: { done: true } }]);
  assert.ok(open.classList.contains('is-done'));
  assert.strictEqual(open.querySelector('.fdf-ok').querySelector('b').textContent, '박반장 처리');
  assert.ok(/^\d{1,2}\/\d{1,2} \d{2}:\d{2}$/.test(open.querySelector('.fdf-ok').querySelector('small').textContent));
  assert.strictEqual(act(open).getAttribute('data-foms-defect-act'), 'unresolve');
  D.dispatch(act(open), 'click');
  assert.strictEqual(calls.length, 1, '답을 기다리는 줄은 다시 보내지 않는다');
  reply(200, { success: true, data: { defect: { id: 1, resolved: true, by: '박반장', at: 'x', at_label: DONE_AT } }, error: null });
  await flush(); await flush();
  assert.strictEqual(ser(endOf(open)), DONE_END, 'JS 끝 칸 = 서버가 그린 처리된 줄 끝 칸');
  assert.strictEqual(status.textContent, '정하늘 불량을 처리했어요');
  assert.ok(!status.classList.contains('is-bad'));
  assert.strictEqual(tab(), TAB, '탭 숫자(오늘 알린 수)는 그대로');
  // 2) [처리 취소] — 서버가 그린 처리 전 줄과 같은 꼴
  D.dispatch(act(open), 'click');
  assert.deepStrictEqual(calls[1], { url: url(open), method: 'POST', body: { done: false } });
  assert.ok(!open.classList.contains('is-done'));
  reply(200, { success: true, data: { defect: { id: 1, resolved: false, by: null, at: null, at_label: null } }, error: null });
  await flush(); await flush();
  assert.strictEqual(ser(endOf(open)), OPEN_END);
  assert.strictEqual(status.textContent, '정하늘 불량 처리를 취소했어요');
  // 3) 먼저 처리한 사람이 있으면 서버 값(그 이름)으로 맞춘다
  D.dispatch(act(open), 'click');
  reply(200, { success: true, data: { defect: { id: 1, resolved: true, by: '정관리', at: 'x', at_label: '12/1 09:05' } }, error: null });
  await flush(); await flush();
  assert.strictEqual(open.querySelector('.fdf-ok').querySelector('b').textContent, '정관리 처리');
  assert.strictEqual(open.querySelector('.fdf-ok').querySelector('small').textContent, '12/1 09:05');
  // 4) 거절(403) — 원래대로(처리된 줄 그대로) + 서버 글, 빨간 상태 줄
  const before = ser(endOf(open));
  D.dispatch(act(open), 'click');
  assert.ok(!open.classList.contains('is-done'));
  reply(403, { success: false, data: { code: 'RESOLVE_FORBIDDEN' }, error: '불량 처리는 반장과 관리자만 할 수 있어요.' });
  await flush(); await flush();
  assert.strictEqual(ser(endOf(open)), before);
  assert.ok(open.classList.contains('is-done'));
  assert.strictEqual(status.textContent, '불량 처리는 반장과 관리자만 할 수 있어요.');
  assert.ok(status.classList.contains('is-bad'));
  // 5) 끊김 — 서버가 그린 처리된 줄의 [처리 취소]가 실패해도 그 사람 · 그 때 글이 그대로 돌아온다
  D.dispatch(act(done), 'click');
  assert.ok(!done.classList.contains('is-done'));
  answer.reject(new TypeError('Failed to fetch'));
  await flush(); await flush();
  assert.strictEqual(ser(endOf(done)), DONE_END);
  assert.ok(done.classList.contains('is-done'));
  assert.strictEqual(status.textContent, '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.');
  // 6) 성공이라도 success 가 참이 아니면 실패로 본다(data.success 검증)
  D.dispatch(act(done), 'click');
  reply(200, { success: false, data: { code: 'DEFECT_NOT_FOUND' }, error: '불량 기록을 찾을 수 없어요. [다시 받기]를 눌러 주세요.' });
  await flush(); await flush();
  assert.strictEqual(ser(endOf(done)), DONE_END);
  assert.strictEqual(status.textContent, '불량 기록을 찾을 수 없어요. [다시 받기]를 눌러 주세요.');
  assert.strictEqual(calls.length, 6);
  assert.strictEqual(tab(), TAB);
  console.log('OK');
})().catch((e) => { console.error(e); process.exit(1); });
