// 시공 완료 준비 창에서 사진을 여러 장 한꺼번에 고르는 흐름(foms-complete-gate.js — 2026-12-16 사장님 '여러 장 고르면 안 올라간다').
// tests/domains/test_complete_gate_multi_upload.py 가 돌린다. 가짜 DOM 은 이 파일 안에서 손으로 만든다.
// - 15초 쓰기 길(fomsMutationFetch)로 파일을 보내면 운영처럼 시간 초과로 돌려준다 — 그 길을 쓰면 사진이 사라진다.
// - 공용 올리기(fomsUploadOrderAttachmentsBatch)는 가짜로 한 장씩 결과를 돌려준다.
// - 증빙 등록(construction/evidence)은 한 번에 하나만 돌아야 한다(같은 주문 기록을 동시에 고치지 않게).
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.resolve(__dirname, '..', '..');
const SRC = fs.readFileSync(path.join(root, 'static/js/construction/foms-complete-gate.js'), 'utf8');
const ORDER = '77';
const TIMEOUT_MSG = '요청 시간이 초과되었습니다.';

function stub() {
  const attrs = {};
  return {
    textContent: '', hidden: true, disabled: false, children: [],
    classList: { toggle() {}, add() {}, remove() {}, contains: () => false },
    style: { setProperty() {}, removeProperty() {} },
    getAttribute: (k) => (k in attrs ? attrs[k] : null),
    setAttribute: (k, v) => { attrs[k] = String(v); },
    removeAttribute: (k) => { delete attrs[k]; },
    hasAttribute: (k) => k in attrs,
    removeChild(c) { this.children = this.children.filter((x) => x !== c); c.parentNode = null; },
  };
}

function makeWorld(batchPlan) {
  const listeners = {};
  const els = {};
  const sheet = stub();
  sheet.setAttribute('data-order-id', ORDER);
  sheet.querySelector = (sel) => { els[sel] = els[sel] || stub(); return els[sel]; };
  sheet.querySelectorAll = () => [];
  const thumbs = () => sheet.querySelector('[data-foms-cgate-thumbs="after"]');
  const errEl = () => sheet.querySelector('[data-foms-cgate-error]');
  const log = { fileWrites: [], batches: [], evidence: [], maxInFlight: 0 };
  let inFlight = 0;
  const after = [];
  const document = {
    body: stub(),
    addEventListener(t, f) { (listeners[t] = listeners[t] || []).push(f); },
    removeEventListener() {},
    dispatchEvent() {},
    querySelector: (sel) => (sel === '[data-foms-cgate-sheet]' ? sheet : null),
    querySelectorAll: () => [],
    createElement: () => stub(),
  };
  const ctx = {
    console, JSON, Promise, Date, Math, Object, Array, String, Number, Boolean, RegExp, Error, encodeURIComponent,
    setTimeout, clearTimeout, document,
    navigator: { userAgent: 'Mozilla/5.0 (Linux; Android 14)' },
    CustomEvent: function CustomEvent(type, init) { this.type = type; this.detail = init && init.detail; },
    URL: { createObjectURL: () => 'blob:x', revokeObjectURL() {} },
    FormData: function FormData() { this.append = () => {}; },
    fetch: (url) => { log.fileWrites.push(String(url)); return Promise.reject(new Error('fetch not expected')); },
    FomsCgateThumbs: {
      init() {}, seed() {},
      add(box, kind, opts) { const img = { parentNode: box, kind, name: opts.name, doneId: null }; box.children.push(img); return img; },
      done(img, id) { img.doneId = id; },
    },
    fomsMutationFetch(url, opts) {
      url = String(url);
      if (/\/construction\/evidence$/.test(url)) {
        const body = JSON.parse(opts.body);
        log.evidence.push(body.attachment_id);
        inFlight += 1;
        log.maxInFlight = Math.max(log.maxInFlight, inFlight);
        return new Promise((resolve) => setImmediate(() => {
          inFlight -= 1;
          after.push(body.attachment_id);
          resolve({ ok: true, kind: 'ok', status: 200, data: { success: true, data: { after: after.slice() } } });
        }));
      }
      // 파일을 15초 쓰기 길로 보내면(멀티파트 · 저장소 세션 · 완료 알림) 운영처럼 시간 초과로 끝난다.
      log.fileWrites.push(url);
      return Promise.resolve({ ok: false, kind: 'timeout', status: 0, data: {}, message: TIMEOUT_MSG });
    },
    fomsUploadOrderAttachmentsBatch(opts) {
      log.batches.push(opts);
      return (async () => {
        const results = [];
        let ok = 0;
        for (let i = 0; i < opts.files.length; i += 1) {
          await new Promise((r) => setImmediate(r));
          const good = batchPlan(i);
          const result = good ? { success: true, attachment: { id: 500 + i } } : { success: false, message: '사진 한 장을 못 올렸습니다.' };
          if (good) ok += 1;
          results.push(result);
          opts.onFileDone({ done: i + 1, total: opts.files.length, entry: { originalFile: opts.files[i], file: opts.files[i] }, result });
        }
        return { ok, total: opts.files.length, results, preparedFiles: [] };
      })();
    },
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(SRC, ctx);
  const pick = (n) => {
    const files = Array.from({ length: n }, (_, i) => ({ name: `after_${i + 1}.jpg`, type: 'image/jpeg', size: 3000000 }));
    const input = stub();
    input.files = files;
    input.value = 'C:\\fakepath\\after_1.jpg';
    input.setAttribute('data-foms-cgate-input', 'after');
    input.closest = (sel) => (sel === '[data-foms-cgate-input]' ? input : (sel === '[data-foms-cgate-sheet]' ? sheet : null));
    (listeners.change || []).forEach((f) => f({ target: input }));
    return files;
  };
  const settle = async () => { for (let i = 0; i < 80; i += 1) { await new Promise((r) => setImmediate(r)); } };
  return { pick, settle, log, thumbs, errEl };
}

(async () => {
  // 1) 6장을 한꺼번에 고른다 — 6장 모두 올라가고 증빙에 6장이 들어간다.
  {
    const w = makeWorld(() => true);
    const files = w.pick(6);
    await w.settle();
    assert.deepStrictEqual(w.log.fileWrites, [], '사진 파일을 15초 쓰기 길로 보내지 않는다: ' + w.log.fileWrites.join(', '));
    assert.strictEqual(w.log.batches.length, 1, '공용 올리기를 한 번에 부른다');
    const b = w.log.batches[0];
    assert.strictEqual(b.files.length, 6);
    assert.ok(b.files.every((f, i) => f === files[i]), '고른 사진을 그대로 넘긴다');
    assert.strictEqual(String(b.orderId), ORDER);
    assert.strictEqual(b.category, 'construction');
    assert.strictEqual(b.folder, `orders/${ORDER}/construction`);
    assert.deepStrictEqual(w.log.evidence, [500, 501, 502, 503, 504, 505], '올린 사진마다 증빙에 등록한다');
    assert.strictEqual(w.log.maxInFlight, 1, '증빙 등록은 한 장씩 차례로');
    const kids = w.thumbs().children;
    assert.strictEqual(kids.length, 6, '미리보기 6장이 남는다');
    assert.deepStrictEqual(kids.map((k) => k.doneId), [500, 501, 502, 503, 504, 505], '미리보기마다 올린 사진 번호가 붙는다');
    assert.ok(w.errEl().hidden, '오류 글이 없다');
  }
  // 2) 4장 가운데 1장만 실패 — 그 미리보기만 빠지고 나머지 3장은 그대로 등록된다.
  {
    const w = makeWorld((i) => i !== 1);
    w.pick(4);
    await w.settle();
    assert.deepStrictEqual(w.log.evidence, [500, 502, 503]);
    const kids = w.thumbs().children;
    assert.deepStrictEqual(kids.map((k) => k.name), ['after_1.jpg', 'after_3.jpg', 'after_4.jpg'], '실패한 한 장만 빠진다');
    assert.ok(kids.every((k) => k.doneId), '남은 미리보기는 다 올라간 표시');
    assert.ok(!w.errEl().hidden && w.errEl().textContent, '실패를 알린다');
  }
  console.log('OK');
})().catch((e) => { console.error(e && e.stack ? e.stack : e); process.exit(1); });
