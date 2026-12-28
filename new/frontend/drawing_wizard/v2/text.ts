/**
 * 칸 머리 위 글자(자재표 · 특이 사항 · 강조 문구)를 지켜본다. 자동 배치로 정리한 시트에서만 움직인다.
 * - 글을 고쳐 크기가 달라지면 잠시 뒤 한 번 다시 배치한다. 그러지 않으면 넓어진 자재표 열이 옆 열을 덮는다.
 * - 손으로 옮기면 그 글자를 고정한다(양식의 `v2_pin`). 그러지 않으면 다음 배치가 벌려 둔 간격을 되돌린다. 자재표는 한 열만 옮겨도 줄 전체를 고정한다.
 */
import type { Sheet, SheetObject, TextObject } from '../core/types';
import { COLGAP } from './layout-base';
import { formatPins, MOVE_TOL, parsePins, role, textBox } from './slots';
import type { CoreEvent, V2Api } from './types';

export const WAIT = 450;
/** `init` 이 넣는다. 그 전에는 아무도 이 파일의 듣기를 부르지 않는다. */
let api!: V2Api;
let seen = { sheet: '', sig: '' };
let timer = 0;
let drawn: Record<string, [number, number]> = {}; // 마지막으로 그린 칸 머리 위 글자 자리(끌기 전)

function isBomText(o: SheetObject): o is TextObject { return role(o) === 'bom'; }

function heads(sheet: Sheet): TextObject[] {
  return sheet.objects.filter(function (o): o is TextObject { return o.type === 'text' && role(o) !== 'free'; });
}

/** 자동 배치로 정리한 시트인가. 자유 배치에서는 손대지 않는다. */
function isArranged(sh: Sheet): boolean { return api.mode() === 'auto' && !!sh.form.v2_layout; }

/** 칸 머리 위 글자 크기 지문 — id · 폭 · 높이(자리는 빼서 배치가 옮겨도 그대로, 글이 바뀌면 달라진다). */
export function sig(sheet: Sheet): string {
  return heads(sheet).map(function (o) { const b = textBox(o); return o.id + ':' + Math.round(b.w) + 'x' + Math.round(b.h); }).sort().join(' ');
}

/** 자재표 열을 왼쪽부터 — 앞 열들 끝 + COLGAP 보다 붙은 열만 오른쪽으로 민다(잠긴 열은 그대로 두고 그 뒤를 민다). 민 열의 수를 준다. */
export function respace(bom: TextObject[]): number {
  let n = 0, end = -Infinity;
  bom.slice().sort(function (a, b) { return a.x - b.x; }).forEach(function (c) {
    const min = Math.round(end + COLGAP);
    if (c.x < min && !c.locked) { c.x = min; n += 1; }
    const b = textBox(c);
    end = Math.max(end, b.x + b.w);
  });
  return n;
}

/** 손으로 옮긴 칸 머리 위 글자를 고정한다. 자재표는 줄 전체다. 새로 고정한 수를 준다. */
export function pin(sheet: Sheet, ids: string[]): number {
  const all = heads(sheet), map = parsePins(sheet.form.v2_pin);
  let list = all.filter(function (o) { return ids.indexOf(o.id) >= 0; }), n = 0;
  if (list.some(isBomText)) { list = list.concat(all.filter(isBomText)); }
  list.forEach(function (o) { if (!map[o.id]) { map[o.id] = true; n += 1; } });
  if (!n) { return 0; }
  const text = formatPins(map, sheet.objects);
  if (text) { sheet.form.v2_pin = text; } else { delete sheet.form.v2_pin; }
  return n;
}

/** 자재표 열이 겹치면 벌리고 다시 그린다. */
function spread(sh: Sheet): void {
  if (respace(sh.objects.filter(isBomText))) { api.core.markDirty(); api.core.redraw(); }
}

function run(): void {
  timer = 0;
  const core = api.core, sh = core.sheet();
  if (!sh || sh.id !== seen.sheet || !isArranged(sh)) { return; }
  if (core.editing() || core.dragging()) { timer = window.setTimeout(run, WAIT); return; }
  const pins = parsePins(sh.form.v2_pin);
  const pinned = api.settings().lockMoved !== false && sh.objects.some(function (o) { return isBomText(o) && pins[o.id]; });
  if (pinned) { spread(sh); }   // 고정된 줄은 그 자리에서
  api.arrange('text', {});
}

/** 그린 뒤 — 시트가 같고 글자 크기 지문이 바뀌었으면 다시 배치를 예약한다. */
function check(): void {
  const core = api.core, sh = core.sheet();
  if (!sh) { return; }
  drawn = {};
  heads(sh).forEach(function (o) { drawn[o.id] = [o.x || 0, o.y || 0]; });
  const s = sig(sh);
  if (seen.sheet !== sh.id) { seen = { sheet: sh.id, sig: s }; return; }   // 시트를 열거나 바꿨다 — 지문만
  if (s === seen.sig) { return; }
  seen.sig = s;
  if (!isArranged(sh) || !core.canSave()) { return; }
  if (timer) { window.clearTimeout(timer); }
  timer = window.setTimeout(run, WAIT);
}

/** 그린 자리에서 MOVE_TOL 넘게 옮겼나. 더블클릭하다 손이 밀린 것은 옮긴 것이 아니다. */
function isDragged(o: TextObject): boolean {
  const was = drawn[o.id];
  return !was || Math.abs((o.x || 0) - was[0]) > MOVE_TOL || Math.abs((o.y || 0) - was[1]) > MOVE_TOL;
}

/** 끌기 · 크기 바꾸기를 마쳤다 — 칸 머리 위 글자를 옮겼으면 고정하고, 그림이 겹치면 비켜 다시 놓는다. */
function moved(event?: CoreEvent): void {
  const core = api.core, sh = core.sheet(), ids = (event && event.ids) || [];
  if (!sh || !isArranged(sh) || api.settings().lockMoved === false || !core.canSave()) { return; }
  const mine = heads(sh).filter(function (o) { return ids.indexOf(o.id) >= 0 && isDragged(o); });
  if (!mine.length) { return; }
  pin(sh, mine.map(function (o) { return o.id; }));
  if (mine.some(isBomText)) { spread(sh); }   // 옆 열 위에 놓았으면 뒤 열을 민다
  api.arrange('pin', {});   // 이미 고정된 글자를 또 옮겨도 — 그림이 새 자리를 비켜 간다
}

export function init(given: V2Api): void {
  api = given;
  api.core.on('render', check);
  api.core.on('moved', moved);
}
