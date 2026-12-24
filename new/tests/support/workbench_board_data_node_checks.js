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
// 날짜 칸마다 줄 id · 고른 날의 칸(켜진 칸만)마다 카드 id — "날짜 칸 숫자 = 아래 칸 합계" 확인용.
const tileIds = ['late', 'later', 'none'];
c.weeks.forEach((w) => {
  w.tiles.forEach((t) => { if (!t.off) tileIds.push(t.id); });
  if (w.weekend.show) tileIds.push(w.weekend.id);
});
const tiles = {};
tileIds.forEach((id) => { tiles[id] = c.dayRows(id).map((r) => r.id); });
const pick = D.pickList(S, c);
const cols = {};
D.ORDER.filter((st) => !S.hide[st]).forEach((st) => { cols[st] = D.colRows(pick.list, st).map((r) => r.id); });
console.log(JSON.stringify({
  tiles,
  cols,
  sel: S.sel,
  order: D.ORDER,
  rows: all.map((r) => ({ id: r.id, st: r.st, mine: r.mine, lateFlag: r.lateFlag })),
  day: S.day,
  counts: c.counts,
  lateIds: c.lateRows.map((r) => r.id),
  visibleIds: c.rows.map((r) => r.id),
}));
