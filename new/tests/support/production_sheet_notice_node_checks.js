// 작업 시트 단추 뒤 결과 글(시뮬 ⑥ 2026-11-29) — foms-production-sheet-rework.js 의 done() · 다시 받은 화면 상태 줄을 Node 로 돌린다.
// tests/domains/test_production_flow_polish_1129.py 가 부른다. want = argv[2] {cases: [[orderId, serverText, path], …]}.
// 화면 하나(저장 → 새로고침 전) · 다음 화면(같은 sessionStorage, 상태 줄이 있는 작업 시트)을 차례로 만든다. 결과는 stdout JSON.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.resolve(__dirname, '..', '..');
const src = fs.readFileSync(path.join(root, 'static/js/production/foms-production-sheet-rework.js'), 'utf8');
const want = JSON.parse(process.argv[2]);
const store = {};
const sessionStorage = {
  getItem: (k) => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }, removeItem: (k) => { delete store[k]; },
};

function classList() {
  const set = new Set();
  return { add: (c) => set.add(c), remove: (c) => set.delete(c), toString: () => Array.from(set).sort().join(' ') };
}
function load(page) {
  const timers = [];
  const document = {
    readyState: 'complete', addEventListener() {}, contains: () => true,
    querySelector: (s) => (s === '[data-foms-prod-sheet-page]' ? page : null),
  };
  const ctx = { console, JSON, Date, Math, Object, Array, String, Number, document, sessionStorage,
    setTimeout: (f, ms) => { timers.push({ f, ms }); return timers.length; } };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(src, ctx);
  return { ctx, timers };
}
function sheetPage(orderId) {
  const line = { textContent: '', classList: classList() };
  return { line, getAttribute: (a) => (a === 'data-order-id' ? String(orderId) : null),
    querySelector: (s) => (s === '[data-foms-sheet-status]' ? line : null) };
}

const out = [];
for (const c of want.cases) {
  const before = load(null);
  before.ctx.FomsSheetRework.done(c[0], c[1], c[2]);
  const page = sheetPage(c[0]);
  const after = load(page);
  const shown = { text: page.line.textContent, cls: page.line.classList.toString(), ms: after.timers.map((t) => t.ms) };
  after.timers.splice(0).forEach((t) => t.f());
  shown.later = page.line.textContent;
  shown.left = Object.keys(store).length;
  out.push(shown);
}
process.stdout.write(JSON.stringify(out));
