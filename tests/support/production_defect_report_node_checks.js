// 생산 불량 알리기 창(foms-production-defect-report.js — 설계서 2026-12-01 불량 모아 보기 §2-2 · §4-2 · §8-1 ③, 사장님 답 139 · 162).
// tests/domains/test_production_defect_report_screen.py 가 서버가 그린 진짜 작업 시트(스위치 켬)를 파일로 써서 넘긴다(argv[2]) — 그 화면의
// [불량 알리기] · 창 조각 위에서 JS 를 돌린다. 공용 올리기(fomsUploadOrderAttachmentsBatch) · 쓰기 래퍼(fomsMutationFetch)는 가짜로 손으로 푼다.
// 가짜 DOM = production_fake_dom.js. 이름은 지어낸 값이다.
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const { fakeDom } = require('./production_fake_dom.js');

const root = path.resolve(__dirname, '..', '..');
const SRC = fs.readFileSync(path.join(root, 'static/js/production/foms-production-defect-report.js'), 'utf8');
const want = JSON.parse(process.argv[3]);
const D = fakeDom();
const body = D.parse(fs.readFileSync(process.argv[2], 'utf8'));
const posts = []; // 알리기 요청 {url, key, body}
const uploads = []; // 공용 올리기 부름(옵션)
let postAnswer = null;
let upAnswer = null;
let blobs = 0;
const revoked = [];
let uuid = 0;
const document = {
  body, readyState: 'complete', activeElement: null,
  querySelector: (s) => body.querySelector(s), querySelectorAll: (s) => body.querySelectorAll(s),
  createElement: (t) => D.makeEl(t.toLowerCase()), addEventListener(t, f) { (D.docListeners[t] = D.docListeners[t] || []).push(f); },
  removeEventListener() {}, contains: (n) => body.contains(n),
};
const ctx = {
  console, JSON, Promise, Date, Math, Object, Array, String, Number, Boolean, RegExp, Error, encodeURIComponent, isNaN,
  document, setTimeout: () => 0, clearTimeout() {},
  crypto: { randomUUID: () => `key-${++uuid}` },
  URL: { createObjectURL: () => `blob:${++blobs}`, revokeObjectURL: (u) => revoked.push(u) },
  fomsMutationFetch: (url, opts) => {
    posts.push({ url, method: opts.method, key: opts.headers['Idempotency-Key'], body: JSON.parse(opts.body) });
    return new Promise((resolve) => { postAnswer = resolve; });
  },
  fomsUploadOrderAttachmentsBatch: (opts) => { uploads.push(opts); return new Promise((resolve) => { upAnswer = resolve; }); },
};
ctx.window = ctx;
vm.createContext(ctx);
const run = () => vm.runInContext(SRC, ctx);
const flush = async () => { for (let i = 0; i < 6; i += 1) { await new Promise((r) => setImmediate(r)); } };
const $ = (s) => body.querySelector(s);
const box = $('[data-foms-defect-report]');
const opener = $('[data-foms-defect-open]');
const send = $('[data-foms-defect-report-send]');
const err = $('[data-foms-defect-report-error]');
const memo = $('[data-foms-defect-report-memo]');
const file = $('[data-foms-defect-report-file]');
const chip = (r) => box.querySelector(`[data-foms-defect-report-reason="${r}"]`);
const click = (el) => D.dispatch(el, 'click');
const status = $('[data-foms-sheet-status]');
const recent = $('[data-foms-sheet-defect-recent]');
const net = $('[data-foms-sheet-net]');
const URL_ = `/api/orders/${want.order_id}/production/defect`;
const OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
let fileClicks = 0;
file.click = () => { fileClicks += 1; };
const photoFile = { name: 'defect.jpg', type: 'image/jpeg', size: 2048 };
const pickPhoto = (f) => { click($('[data-foms-defect-report-pick]')); file.files = [f]; file.value = 'C:\\fakepath\\defect.jpg'; D.dispatch(file, 'change'); };
const ok = (data) => ({ ok: true, kind: 'ok', status: 200, data: { success: true, data, error: null } });

(async () => {
  assert.ok(box && opener && send && status && recent && net, '서버 화면에 창 · 단추 · 상태 줄이 있다');
  assert.ok(box.hidden, '처음엔 닫혀 있다');
  run();
  run(); // 셸 조각 교체로 다시 실행돼도 문서 리스너는 한 번
  const docKeys = [];
  D.docListeners.keydown = (D.docListeners.keydown || []).concat([(e) => docKeys.push(e.key)]); // 뒤 화면(작업 시트 ← → 등) 자리

  // 1) [불량 알리기] = 창만 연다(요청 0), 손님 이름 · #번호, 첫 칩에 포커스, 뒤 화면 굴림 잠금
  click(opener);
  assert.ok(!box.hidden && box.getAttribute('aria-hidden') === 'false');
  assert.strictEqual($('[data-foms-defect-report-who]').textContent, `${want.name} #${want.order_id}`);
  assert.strictEqual(D.focused[D.focused.length - 1], chip('자재 불량'));
  assert.ok(body.classList.contains('foms-reason-sheet-open'));
  assert.strictEqual(send.getAttribute('aria-disabled'), 'true');
  assert.strictEqual(posts.length + uploads.length, 0);
  // 2) 사유 없이 [알리기] = 요청 0 + 안내 글
  click(send);
  assert.strictEqual(posts.length, 0);
  assert.ok(!err.hidden && err.textContent === '사유를 골라 주세요.');
  // 3) 창 안 키는 뒤 화면까지 안 간다 · Esc = 닫기 · 그냥 닫으면 요청 0
  D.dispatch(chip('파손'), 'keydown', { key: 'ArrowRight' });
  assert.deepStrictEqual(docKeys, [], '← → 가 뒤 도면 넘기기로 새지 않는다');
  D.dispatch(chip('파손'), 'keydown', { key: 'Escape' });
  assert.ok(box.hidden && !body.classList.contains('foms-reason-sheet-open'));
  assert.strictEqual(D.focused[D.focused.length - 1], opener, '닫으면 [불량 알리기]로 포커스가 돌아간다');
  assert.strictEqual(posts.length + uploads.length, 0);

  // 4) 사유만 = 누름 셋([불량 알리기] → 사유 → [알리기]), 요청 하나 · 열쇠 머리글, 잘되면 창 닫힘 · 상태 줄 · 최근 불량
  click(opener);
  assert.ok(err.hidden && chip('파손').getAttribute('aria-pressed') === 'false', '다시 열면 처음 상태');
  click(chip('파손'));
  assert.strictEqual(chip('파손').getAttribute('aria-pressed'), 'true');
  assert.strictEqual(send.getAttribute('aria-disabled'), null);
  click(send);
  click(send); // 답을 기다리는 동안 또 눌러도 요청 그대로
  await flush();
  assert.strictEqual(posts.length, 1);
  assert.deepStrictEqual(posts[0], { url: URL_, method: 'POST', key: 'key-2', body: { reason: '파손' } });
  assert.strictEqual(send.textContent, '알리는 중…');
  postAnswer(ok({ defect_id: 1, latest: { reason: '파손', at: '2026-12-01T06:50:00+00:00', by_name: '박반장' }, total: 1 }));
  await flush();
  assert.ok(box.hidden, '알리면 창이 닫힌다');
  assert.ok(/^저장됨 \d{2}:\d{2} · 불량을 알렸어요$/.test(status.textContent), status.textContent);
  assert.ok(status.classList.contains('is-ok') && !recent.hidden);
  assert.ok(/^최근 불량 · 파손 · 박반장 12\/1 \d{2}:50$/.test(recent.textContent), recent.textContent);
  assert.strictEqual(send.textContent, '알리기');

  // 5) 사진 + 메모 — 사진을 못 올리면 알리지 않고 창에 남는다(답 162). 알리기 요청 0
  click(opener);
  click(chip('가공 오류'));
  memo.value = '  문짝   모서리가\n찍혔어요 ';
  pickPhoto(photoFile);
  assert.strictEqual(fileClicks, 1, '[사진 넣기] = 파일 칸을 연다');
  assert.ok(!$('[data-foms-defect-report-preview]').hidden && $('[data-foms-defect-report-img]').src === 'blob:1');
  assert.strictEqual(file.value, '', '같은 사진을 다시 골라도 바뀜이 오게 비운다');
  click(send);
  assert.strictEqual(uploads.length, 1);
  const up = uploads[0];
  assert.deepStrictEqual([up.orderId, up.category, up.folder, up.useDirectUpload, up.maxLongSide, up.files.length, up.files[0] === photoFile],
    [String(want.order_id), 'production', `orders/${want.order_id}/production/defect`, true, 1920, 1, true]);
  assert.strictEqual(send.textContent, '사진 올리는 중…');
  upAnswer({ ok: 0, total: 1, results: [{ success: false, message: '업로드 실패' }] });
  await flush();
  assert.strictEqual(posts.length, 1, '사진을 못 올리면 알리기 요청 0');
  assert.ok(!box.hidden && err.textContent === '사진을 올리지 못했어요. 다시 누르거나 사진을 빼고 알려 주세요.');
  assert.strictEqual(send.textContent, '알리기');
  // 6) 다시 누름 — 이번엔 올라감(첨부 77) → 알리기 한 번(같은 창 열쇠), 연결 끊김 = 창에 남음 · 글 · 연결 줄
  click(send);
  assert.strictEqual(uploads.length, 2);
  upAnswer({ ok: 1, total: 1, results: [{ success: true, attachment: { id: 77 } }] });
  await flush();
  assert.strictEqual(posts.length, 2);
  const second = posts[1];
  assert.deepStrictEqual(second, { url: URL_, method: 'POST', key: 'key-3', body: { reason: '가공 오류', memo: '문짝 모서리가 찍혔어요', attachment_id: 77 } });
  postAnswer({ ok: false, kind: 'network', status: 0, data: {}, message: '' });
  await flush();
  assert.ok(!box.hidden && err.textContent === OFFLINE);
  assert.ok(net.classList.contains('is-bad') && net.textContent === '연결 끊김');
  // 7) 다시 누름 = 사진 다시 안 올림 · 같은 열쇠 · 같은 첨부 번호
  click(send);
  await flush();
  assert.strictEqual(uploads.length, 2, '알리기만 실패했으면 사진을 다시 올리지 않는다');
  assert.deepStrictEqual(posts[2], second, '같은 열쇠 · 같은 몸');
  postAnswer(ok({ defect_id: 2, latest: { reason: '가공 오류', at: '2026-12-01T07:00:00+00:00', by_name: '박반장' }, total: 2 }));
  await flush();
  assert.ok(box.hidden && net.classList.contains('is-ok'));
  assert.deepStrictEqual(revoked, ['blob:1'], '닫으면 미리 보기 주소를 놓는다');

  // 8) [빼기] — 사진 없이 사유 · 메모만(올리기 0), 서버 거절 글은 그대로 창에
  click(opener);
  click(chip('기타'));
  pickPhoto(photoFile);
  click($('[data-foms-defect-report-drop]'));
  assert.ok($('[data-foms-defect-report-preview]').hidden);
  click(send);
  await flush();
  assert.strictEqual(uploads.length, 2);
  assert.deepStrictEqual(posts[3].body, { reason: '기타' });
  postAnswer({ ok: false, kind: 'error', status: 400, data: { success: false, data: { code: 'MEMO_TOO_LONG' }, error: '메모는 100자까지 적을 수 있어요.' } });
  await flush();
  assert.ok(!box.hidden && err.textContent === '메모는 100자까지 적을 수 있어요.');
  // 9) 앞 누름이 이미 들어갔는데 바꿔 다시 누름(같은 열쇠 · 다른 몸) = 엔진 409 → 알아듣는 글
  click(send);
  await flush();
  assert.strictEqual(posts.length, 5);
  postAnswer({ ok: false, kind: '409', status: 409, data: { success: false, error: 'idempotency key reused with a different request hash.', code: 'IDEMPOTENCY_KEY_CONFLICT' } });
  await flush();
  assert.strictEqual(err.textContent, '이미 알린 불량이에요. 바꾼 내용은 들어가지 않았어요.');
  // 10) 사진을 올리는 동안 창을 닫으면 그 뒤 알리지 않는다(올라간 사진은 주문 첨부에 그대로 — 답 163)
  click($('[data-foms-defect-report-close]'));
  click(opener);
  click(chip('파손'));
  pickPhoto({ name: 'b.jpg', type: 'image/jpeg', size: 10 });
  click(send);
  assert.strictEqual(uploads.length, 3);
  click($('[data-foms-defect-report-close]'));
  upAnswer({ ok: 1, total: 1, results: [{ success: true, attachment: { id: 78 } }] });
  await flush();
  assert.strictEqual(posts.length, 5, '닫은 창은 알리지 않는다');
  // 11) 그림 아닌 파일은 받지 않는다
  click(opener);
  pickPhoto({ name: 'a.pdf', type: 'application/pdf', size: 10 });
  assert.ok($('[data-foms-defect-report-preview]').hidden && err.textContent === '사진을 다시 찍어 주세요.');
  console.log('OK');
})().catch((e) => { console.error(e); process.exit(1); });
