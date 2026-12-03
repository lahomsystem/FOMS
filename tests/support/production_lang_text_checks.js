// 영어 보기 글 조각 바꾸기(static/js/production/foms-production-stylus-tap.js 맨 위 window.FomsProdLang.text · tree) — 작은 가짜 화면에서 돌린다.
// tests/domains/test_production_lang_board.py 가 부른다. 표준 입력 = {words: 영어 표(JSON 글 — 없으면 한글 화면), cases: [글 조각]}(표가 길어 명령 줄 대신)
// 결과 stdout JSON {text: [바꾼 글], tree: 가짜 마디 묶음을 tree() 로 바꾼 뒤 글 · 읽기 글 칸, alias: 파일 안 별명이 같은 함수인지}.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.resolve(__dirname, '..', '..');
const want = JSON.parse(fs.readFileSync(0, 'utf8'));

function Node(type, data, attrs) {
  this.nodeType = type; this.data = data || ''; this.attrs = attrs || {}; this.firstChild = null; this.nextSibling = null;
}
Node.prototype.getAttribute = function (k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; };
Node.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); };
function kids(parent, list) { list.reduce((prev, n) => { if (prev) { prev.nextSibling = n; } else { parent.firstChild = n; } return n; }, null); return parent; }

const box = new Node(1, '', want.words ? { 'data-foms-prod-words': want.words } : {});
const doc = {
  readyState: 'complete',
  querySelector: (sel) => (sel === '[data-foms-prod-words]' && want.words ? box : null),
  addEventListener() {},
  removeEventListener() {},
};
const win = { document: doc, location: { search: '' }, addEventListener() {}, removeEventListener() {} };
win.window = win;
const ctx = vm.createContext(Object.assign(win, { Date, JSON, Math, String, Number, Object, Array, RegExp }));
vm.runInContext(fs.readFileSync(path.join(root, 'static/js/production/foms-production-stylus-tap.js'), 'utf8'), ctx);
const L = ctx.FomsProdLang;

const text = want.cases.map((s) => L.text(s));
// tree(): 글 마디 · 읽기 글 칸(aria-label · data-pp-why)이 바뀌고, 사람 이름 마디는 그대로
const card = kids(new Node(1, '', { 'aria-label': '겨울바뀜 도면 1/3 크게 보기', 'data-pp-why': '보류 중인 주문이에요. 반장에게 풀어 달라고 해 주세요.' }),
  [new Node(3, ' 엣지 시작 '), new Node(3, '겨울바뀜'), kids(new Node(1, '', {}), [new Node(3, '같은 색 3장')])]);
L.tree(card);
const out = [];
(function walk(n) { for (let c = n.firstChild; c; c = c.nextSibling) { if (c.nodeType === 3) { out.push(c.data); } else { walk(c); } } })(card);
process.stdout.write(JSON.stringify({ text, tree: { nodes: out, aria: card.attrs['aria-label'], why: card.attrs['data-pp-why'] }, has: typeof L.t === 'function' }));
