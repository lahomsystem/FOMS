// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 새 틀 — v2-text. */

export const WAIT = 450;
let api = null;
let seen = { sheet: '', sig: '' };
let timer = 0;
let drawn = {}; // drawn = 마지막으로 그린 칸 머리 위 글자 자리(끌기 전)

function S() { return window.FomsV2Slots; }

function heads(sheet) {
  return ((sheet && sheet.objects) || []).filter(function (o) { const r = S().role(o); return r === 'bom' || r === 'note' || r === 'stamp'; });
}

function laid(sh) { return !!(sh && sh.form && sh.form.v2_layout); }

/** 칸 머리 위 글자 크기 지문 — id · 폭 · 높이(자리는 빼서 배치가 옮겨도 그대로, 글이 바뀌면 달라진다). */
export function sig(sheet) {
  return heads(sheet).map(function (o) { const b = S().textBox(o); return o.id + ':' + Math.round(b.w) + 'x' + Math.round(b.h); }).sort().join(' ');
}

/** 자재표 열을 왼쪽부터 — 앞 열들 끝 + COLGAP 보다 붙은 열만 오른쪽으로 민다(잠긴 열은 그대로 두고 그 뒤를 민다). */
export function respace(bom) {
  let gap = window.FomsV2Layout.COLGAP, cols = (bom || []).slice().sort(function (a, b) { return a.x - b.x; }), n = 0, end = -Infinity;
  cols.forEach(function (c) {
    const min = Math.round(end + gap);
    if (c.x < min && !c.locked) { c.x = min; n += 1; }
    const b = S().textBox(c);
    end = Math.max(end, b.x + b.w);
  });
  return n;
}

/** 손으로 옮긴 칸 머리 위 글자를 고정(form.v2_pin) — 자재표는 줄 전체. → 새로 고정한 수 */
export function pin(sheet, ids) {
  let all = heads(sheet), list = all.filter(function (o) { return (ids || []).indexOf(o.id) >= 0; }), map = S().parsePins(sheet.form.v2_pin), n = 0;
  if (list.some(function (o) { return S().role(o) === 'bom'; })) { list = list.concat(all.filter(function (o) { return S().role(o) === 'bom'; })); }
  list.forEach(function (o) { if (!map[o.id]) { map[o.id] = true; n += 1; } });
  if (!n) { return 0; }
  const text = S().formatPins(map, sheet.objects);
  if (text) { sheet.form.v2_pin = text; } else { delete sheet.form.v2_pin; }
  return n;
}

function run() {
  timer = 0;
  const core = api.core, sh = core.sheet();
  if (!sh || sh.id !== seen.sheet || api.mode() !== 'auto' || !laid(sh)) { return; }
  if (core.editing() || core.dragging()) { timer = window.setTimeout(run, WAIT); return; }
  const bom = sh.objects.filter(function (o) { return S().role(o) === 'bom'; }), pins = S().parsePins(sh.form.v2_pin);
  const pinned = api.settings().lockMoved !== false && bom.some(function (o) { return pins[o.id]; });
  if (pinned && respace(bom)) { core.markDirty(); core.redraw(); }   // 고정된 줄은 그 자리에서
  api.arrange('text', {});
}

/** 그린 뒤 — 시트가 같고 글자 크기 지문이 바뀌었으면 다시 배치를 예약한다. */
function check() {
  const core = api.core, sh = core.sheet();
  if (!sh) { return; }
  drawn = {};
  heads(sh).forEach(function (o) { drawn[o.id] = [o.x || 0, o.y || 0]; });
  const s = sig(sh);
  if (seen.sheet !== sh.id) { seen = { sheet: sh.id, sig: s }; return; }   // 시트를 열거나 바꿨다 — 지문만
  if (s === seen.sig) { return; }
  seen.sig = s;
  if (api.mode() !== 'auto' || !laid(sh) || !core.canSave()) { return; }
  if (timer) { window.clearTimeout(timer); }
  timer = window.setTimeout(run, WAIT);
}

/** 끌기 · 크기 바꾸기를 마쳤다 — 칸 머리 위 글자가 6px 넘게(그림과 같은 MOVE_TOL — 더블클릭하다 손이 밀린 것은 빼고) 옮겨졌으면
    고정하고 그림이 겹치면 비켜 다시 놓는다. */
function moved(d) {
  const core = api.core, sh = core.sheet(), tol = S().MOVE_TOL;
  if (!sh || api.mode() !== 'auto' || api.settings().lockMoved === false || !laid(sh) || !core.canSave()) { return; }
  const ids = ((d && d.ids) || []).filter(function (id) {
    const o = sh.objects.filter(function (x) { return x.id === id; })[0], was = drawn[id];
    return !!o && (!was || Math.abs((o.x || 0) - was[0]) > tol || Math.abs((o.y || 0) - was[1]) > tol);
  }), mine = heads(sh).filter(function (o) { return ids.indexOf(o.id) >= 0; });
  if (!mine.length) { return; }
  pin(sh, ids);
  const bom = sh.objects.filter(function (o) { return S().role(o) === 'bom'; });
  if (mine.some(function (o) { return S().role(o) === 'bom'; }) && respace(bom)) { core.markDirty(); core.redraw(); }   // 옆 열 위에 놓았으면 뒤 열을 민다
  api.arrange('pin', {});   // 이미 고정된 글자를 또 옮겨도 — 그림이 새 자리를 비켜 간다
}

export function init(a) {
  api = a;
  api.core.on('render', check);
  api.core.on('moved', moved);
}
