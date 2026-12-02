// 생산 '불량' 탭 사진 작은 그림(foms-production-defects.js — 설계서 2026-12-01 불량 모아 보기 §2-1-3 · §3-5 ③).
// tests/domains/test_production_defect_report_screen.py 가 서버가 그린 진짜 '불량' 탭(영업 폰 — 처리 단추 없음, 사진 줄 있음)을 파일로 써서
// 넘긴다(argv[2], 사진 key = argv[3]). 작은 그림을 누르면 공용 크게 보기(GlobalImageViewer)에 원본 하나 · 링크 이동은 막고, 크게 보기가
// 없으면 링크 그대로(원본 새 창). 요청 0. 가짜 DOM = production_fake_dom.js.
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const { fakeDom } = require('./production_fake_dom.js');

const root = path.resolve(__dirname, '..', '..');
const SRC = fs.readFileSync(path.join(root, 'static/js/production/foms-production-defects.js'), 'utf8');
const KEY = process.argv[3];
const D = fakeDom();
const body = D.parse(fs.readFileSync(process.argv[2], 'utf8'));
const opened = [];
let fetches = 0;
const document = {
  body, readyState: 'complete', activeElement: null,
  querySelector: (s) => body.querySelector(s), querySelectorAll: (s) => body.querySelectorAll(s),
  createElement: (t) => D.makeEl(t.toLowerCase()), addEventListener(t, f) { (D.docListeners[t] = D.docListeners[t] || []).push(f); },
  removeEventListener() {}, contains: (n) => body.contains(n),
};
const ctx = {
  console, JSON, Promise, Date, Math, Object, Array, String, Number, Boolean, RegExp, Error, encodeURIComponent,
  document, setTimeout: () => 0, clearTimeout() {},
  fetch: () => { fetches += 1; return new Promise(() => {}); },
  GlobalImageViewer: { open: (files, i) => opened.push(JSON.stringify([files, i])) },
};
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(SRC, ctx);
vm.runInContext(SRC, ctx); // 셸 조각 교체로 다시 실행돼도 한 번만 묶인다

const photo = body.querySelector('[data-foms-defect-photo]');
assert.ok(photo, '사진 작은 그림이 서버 화면에 있다');
assert.strictEqual(photo.getAttribute('href'), `/api/files/view/${KEY}`);
const img = photo.querySelector('img');
const ev = D.dispatch(img, 'click'); // 그림을 눌러도 링크 칸이 받는다
assert.ok(ev.defaultPrevented, '크게 보기가 있으면 링크로 안 간다');
assert.deepStrictEqual(opened, [JSON.stringify([[{ view_url: `/api/files/view/${KEY}`, download_url: `/api/files/download/${KEY}`, filename: '불량 사진' }], 0])]);
ctx.GlobalImageViewer = undefined;
const plain = D.dispatch(photo, 'click');
assert.ok(!plain.defaultPrevented, '크게 보기가 없으면 원본 링크 그대로');
assert.strictEqual(opened.length, 1);
assert.strictEqual(fetches, 0);
console.log('OK');
