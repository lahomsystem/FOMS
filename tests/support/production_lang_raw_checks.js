// 영어 보기 — 사람이 적은 글 칸(translate="no") 건너뛰기를 작은 가짜 화면에서 돌린다(static/js/production/foms-production-stylus-tap.js 맨 위).
// tests/domains/test_production_lang_raw.py 가 부른다. 표준 입력 = {words: 영어 표(JSON 글 — 없으면 한글 화면)}.
// 결과 stdout JSON {first: 처음 훑은 뒤 글, observed: 지켜보기 기록을 흘린 뒤 글, raw_attr: L.raw 뒤 translate, name: L.name 결과, text: L.text 결과}.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.resolve(__dirname, '..', '..');
const want = JSON.parse(fs.readFileSync(0, 'utf8'));

function Node(type, data, attrs) {
  this.nodeType = type; this.data = data || ''; this.attrs = attrs || {}; this.firstChild = null; this.nextSibling = null; this.parentNode = null;
}
Node.prototype.getAttribute = function (k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; };
Node.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); };
function kids(parent, list) {
  list.reduce((prev, n) => { n.parentNode = parent; if (prev) { prev.nextSibling = n; } else { parent.firstChild = n; } return n; }, null);
  return parent;
}
const T = (s) => new Node(3, s);
const E = (attrs, list) => kids(new Node(1, '', attrs || {}), list || []);

// 몸통 > 카드: 이름 칸(표지) · 우리 글 · 품목 칸(표지 안 다른 요소까지) · 우리 글
const nameText = T('취소'), stateText = T('완료'), itemText = T('기본'), tailText = T(' 보류 ');
const nameB = E({ translate: 'no' }, [nameText]);
const stateSpan = E({}, [stateText]);
const itemSpan = E({ translate: 'no', 'aria-label': '보류' }, [E({}, [itemText])]);
const card = E({}, [nameB, T(' 취소 '), stateSpan, itemSpan, tailText]);
const box = kids(new Node(1, '', want.words ? { 'data-foms-prod-words': want.words } : {}), [card]);

let observe = null;
const doc = {
  readyState: 'complete',
  querySelector: (sel) => (sel === '[data-foms-prod-words]' && want.words ? box : null),
  addEventListener() {}, removeEventListener() {},
};
const win = { document: doc, location: { search: '' }, addEventListener() {}, removeEventListener() {} };
win.window = win;
win.MutationObserver = function (cb) { observe = cb; this.observe = function () {}; this.disconnect = function () {}; };
const ctx = vm.createContext(Object.assign(win, { Date, JSON, Math, String, Number, Object, Array, RegExp }));
vm.runInContext(fs.readFileSync(path.join(root, 'static/js/production/foms-production-stylus-tap.js'), 'utf8'), ctx);
const L = ctx.FomsProdLang;

const texts = () => ({ name: nameText.data, mid: nameB.nextSibling.data, state: stateText.data, item: itemText.data, tail: tailText.data,
  item_aria: itemSpan.getAttribute('aria-label') });
const first = texts();
// 스크립트가 뒤에 글을 고친다 — 표지 칸 안 글 바꿈(characterData) · 표지 칸에 새 마디(childList) · 보통 칸(대조군)
nameText.data = '보류';
const added = T('완료'); kids(itemSpan, [itemSpan.firstChild, added]);
stateText.data = '보류';
if (observe) {
  observe([{ type: 'characterData', target: nameText }, { type: 'childList', target: itemSpan, addedNodes: [added] },
    { type: 'characterData', target: stateText }]);
}
const observed = Object.assign(texts(), { added: added.data });
const fresh = new Node(1, '', {});
L.raw(fresh);
process.stdout.write(JSON.stringify({ first, observed, raw_attr: fresh.getAttribute('translate'), name: L.name('이시영 · 김재단 외 2'),
  text: ['취소 작업 중', '지금: 다른 사람 작업 중', '보류 · 취소', '담당을 기본에서 완료로 바꿀까요?', '취소'].map((s) => L.text(s)) }));
