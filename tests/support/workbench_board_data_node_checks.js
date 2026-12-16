// 도면 작업실 새 판(B4) data.js 셈 확인 — 입력 JSON {rows, meta, state} 을 받아 prepare · compute 결과를 JSON 으로 낸다.
const fs = require('fs');
const vm = require('vm');
const path = require('path');

const input = JSON.parse(process.argv[2]);
const win = { sessionStorage: { getItem() { return null; }, setItem() {} } };
const ctx = vm.createContext({ window: win, Date, Math, JSON, Object, Array, String, Number });
const file = path.join(__dirname, '..', '..', 'static', 'js', 'drawing', 'workbench-board-data.js');
vm.runInContext(fs.readFileSync(file, 'utf8'), ctx);
const D = win.FomsB4Data;

const all = D.prepare(input.rows, input.meta);
const S = Object.assign(D.loadState(), input.state || {});
const c = D.compute(S, all, input.meta);
console.log(JSON.stringify({
  rows: all.map((r) => ({ id: r.id, st: r.st, mine: r.mine, lateFlag: r.lateFlag })),
  day: S.day,
  counts: c.counts,
  lateIds: c.lateRows.map((r) => r.id),
  visibleIds: c.rows.map((r) => r.id),
}));
