/** 새 시트와 자재 자리표 만들기. */
import { markDirty } from './backup';
import { PRESETS, PRESET_RIGHT_EDGE, PRESET_ROW_LEFT, PRESET_ROW_RIGHT, PRESET_TOP_Y, UI } from './config';
import { currentSheet, recordUndo } from './history';
import { canSave } from './load';
import { partFormBoxes } from './part-arrange';
import type { RawForm } from './raw-types';
import { isFiniteNum, loadPreferredTextSize, normalizeRotation, rid, sizeOrDefault } from './rules';
import { cloneForm } from './saved-shape';
import { nodeById, rebuildAnno, selectById } from './selection';
import { startEditText } from './text-edit';
import { measureRunWidth } from './text-runs';
import { toast } from './toast';
import type { AnnoNode, Box, ImageObject, ShapeObject, Sheet, SheetForm, SheetObject, Size, TextObject } from './types';

/** 글자 상자의 폭과 높이, 그리고 글자 크기. */
type TextBox = Size & { size: number };

export function newSheet(name: string, d: RawForm | null | undefined): Sheet {
  const form = cloneForm(d);
  form.bom_row = '1';   // 자재표 줄을 이미 맨 위에 깔았으니 열 때 `moveBomRowTop` 이 옮기지 않게 한다
  return { id: rid('s-'), name: name, form: form, objects: seedPresetObjects(), presets_seeded: true };
}

/** 새 시트의 맨 위에 한 줄로 까는 자재 자리표. 왼쪽은 현장 사진, 오른쪽 위는 발주 리스트가 쓰니 그 사이에 놓는다. */
export function seedPresetObjects(): TextObject[] {
  const kinds = Object.keys(PRESETS), size = loadPreferredTextSize();
  const objs = kinds.map(function (kind): TextObject {
    return {
      id: rid('o-'), type: 'text', x: 0, y: PRESET_TOP_Y, w: 1,
      text: PRESETS[kind] + '\n', size: size, color: '#000000', bold: false, align: 'left', rotation: 0, autoWidth: true
    };
  });
  const boxes = objs.map(bomTextBox), xs = bomRowXs(boxes) || bomRowXs(boxes, true)!;
  objs.forEach(function (o, i) { o.x = xs[i]!; });
  return objs;
}

/** 글자 상자의 크기. 그림 판과 같은 방법으로 재고, 잴 수 없으면 글자 수로 어림한다. */
function bomTextBox(o: TextObject): TextBox {
  const size = sizeOrDefault(o.size), rows = String(o.text || '').replace(/\n$/, '').split('\n');
  const w = Math.max.apply(null, rows.map(function (r) {
    try { return measureRunWidth(r, size, !!o.bold); } catch (e) { return r.length * size * 0.62; }
  }));
  return { w: Math.ceil(w) + 4, h: Math.round(rows.length * size * 1.25), size: size };
}

/** 자재표를 한 줄로 놓을 x. 오른쪽 끝을 맞추고 글자 크기의 3배씩 띄우며, 넘치면 24 까지 좁힌다.
    그래도 넘치면 null 이다. `force` 면 넘치더라도 왼쪽 끝부터 24 씩 띄워 놓는다. */
function bomRowXs(boxes: TextBox[], force?: boolean): number[] | null {
  if (!boxes.length) { return []; }
  const size = Math.max.apply(null, boxes.map(function (b) { return b.size; })), wsum = boxes.reduce(function (a, b) { return a + b.w; }, 0);
  const n = boxes.length - 1, room = PRESET_ROW_RIGHT - PRESET_ROW_LEFT - wsum;
  let gap = n ? Math.min(size * 3, room / n) : 0;
  let x = PRESET_ROW_RIGHT - wsum - gap * n;
  if (n ? gap < 24 : x < PRESET_ROW_LEFT) {
    if (!force) { return null; }
    gap = 24;
    x = PRESET_ROW_LEFT;
  }
  return boxes.map(function (b) { const at = Math.round(x); x += b.w + gap; return at; });
}

/** 예전에 만든 시트의 자재표를 맨 위 한 줄로 옮기고, 옮겼으면 true 를 돌려준다. 치수를 적은 것도 옮기며, 시트마다 한 번만 한다.
    옮길 자리에 다른 것이 있거나 줄이 들어가지 않으면 완성된 도면을 망치지 않게 그대로 둔다. v2 로 정리한 시트는 v2 가 놓는다. */
export function moveBomRowTop(sheet: Sheet): boolean {
  const form = sheet.form || (sheet.form = {} as SheetForm);
  if (form.bom_row === '1' || form.v2_layout || UI === 'v2') { return false; }
  const boms = bomTexts(sheet);
  if (!boms.length) { form.bom_row = '1'; return false; }
  const target = bomRowPlaces(boms);
  if (!target || !isRowFree(sheet, boms, target)) { return false; }
  const moved = boms.some(function (o, i) { return o.x !== target[i]!.x || o.y !== target[i]!.y; });
  boms.forEach(function (o, i) { o.x = target[i]!.x; o.y = target[i]!.y; });
  form.bom_row = '1';
  return moved;
}

/** 첫 줄이 자재 자리표의 몇째 라벨인지. 자재표가 아니거나 잠갔거나 돌려 놓았으면 -1 이다. */
function bomKind(o: SheetObject | null): number {
  if (!o || o.type !== 'text' || o.locked || normalizeRotation(o.rotation)) { return -1; }
  return Object.values(PRESETS).indexOf(String(o.text || '').split('\n')[0]!.trim());
}

/** 시트의 자재표를 라벨 차례대로, 같은 라벨은 왼쪽부터. */
function bomTexts(sheet: Sheet): TextObject[] {
  return (sheet.objects || []).filter(function (o): o is TextObject { return bomKind(o) >= 0; })
    .sort(function (a, b) { return (bomKind(a) - bomKind(b)) || (a.x - b.x); });
}

/** 맨 위 한 줄에서 저마다 차지할 자리. 줄이 들어가지 않으면 null 이다. */
function bomRowPlaces(boms: TextObject[]): Box[] | null {
  const boxes = boms.map(bomTextBox), xs = bomRowXs(boxes);
  return xs && boxes.map(function (b, i) { return { x: xs[i]!, y: PRESET_TOP_Y, w: b.w, h: b.h }; });
}

/** 놓을 자리에 다른 것이 걸리지 않는지. 크기를 모르는 것이 하나라도 있으면 걸린다고 본다. */
function isRowFree(sheet: Sheet, boms: TextObject[], target: Box[]): boolean {
  const others = (sheet.objects || []).filter(function (o) { return !(boms as SheetObject[]).includes(o); }).map(bomObjBox);
  if (others.some(function (r) { return !r; })) { return false; }
  const taken: Box[] = (others as Box[]).concat(partFormBoxes(sheet));
  return !target.some(function (t) { return taken.some(function (r) { return overlaps(t, r); }); });
}

function overlaps(t: Box, r: Box): boolean { return t.x < r.x + r.w && r.x < t.x + t.w && t.y < r.y + r.h && r.y < t.y + t.h; }

/** 시트의 것이 차지하는 네모. 돌려 놓았거나 크기를 모르면 null 이다. */
function bomObjBox(o: SheetObject): Box | null {
  if (normalizeRotation(o.rotation)) { return null; }
  if (o.type === 'text') { const t = bomTextBox(o); return { x: o.x, y: o.y, w: t.w, h: t.h }; }
  if (o.points && o.points.length >= 2) { return pointsBox(o.points, o.x || 0, o.y || 0); }
  return sizedBox(o as ImageObject | ShapeObject);
}

function pointsBox(points: number[], dx: number, dy: number): Box {
  const xs: number[] = [], ys: number[] = [];
  for (let i = 0; i + 1 < points.length; i += 2) { xs.push(points[i]! + dx); ys.push(points[i + 1]! + dy); }
  const x0 = Math.min(...xs), y0 = Math.min(...ys);
  return { x: x0, y: y0, w: Math.max(...xs) - x0 + 1, h: Math.max(...ys) - y0 + 1 };
}

function sizedBox(o: ImageObject | ShapeObject): Box | null {
  if (o.type === 'ellipse') { return { x: o.x - (o.w || 0) / 2, y: o.y - (o.h || 0) / 2, w: o.w || 0, h: o.h || 0 }; }
  return isFiniteNum(o.w) && isFiniteNum(o.h) ? { x: o.x, y: o.y, w: o.w, h: o.h } : null;
}

/** 라벨만 있고 아직 아무것도 적지 않은 자재 자리표인지. */
export function isPresetPlaceholder(o: SheetObject | null | undefined): boolean {
  if (!o || o.type !== 'text' || o.locked) { return false; }
  const t = String(o.text || '').replace(/\n$/, '');
  return Object.keys(PRESETS).some(function (k) { return PRESETS[k] === t; });
}

/** 정해 둔 글을 시트에 넣고 바로 이어 적게 한다. 넣은 것을 돌려주고, 못 넣으면 null 이다.
    `quiet` 는 여럿을 한 번에 넣을 때 쓴다. 넣기만 하고 고르거나 열지 않으며, 되돌릴 사본은 부른 쪽이 남긴다. */
export function insertPresetText(text: string, bold: boolean, quiet?: boolean): TextObject | null {
  const cs = currentSheet();
  if (!canSave || !cs) { if (!quiet) { toast('제품을 선택해 도면을 먼저 시작하세요.', undefined); } return null; }
  if (!quiet) { recordUndo(); }
  const n = cs.objects.length;
  const o: TextObject = {
    id: rid('o-'), type: 'text', x: 0, y: 95 + (n % 6) * 46, w: 1,
    text: String(text || ''), size: loadPreferredTextSize(), color: '#000000', bold: !!bold, align: 'left', rotation: 0, autoWidth: true
  };
  cs.objects.push(o);
  rebuildAnno();
  // 왼쪽은 현장 사진 자리라 오른쪽 끝에 붙인다. 폭은 방금 그리면서 알았다.
  o.x = Math.max(0, PRESET_RIGHT_EDGE - (o.w || 1));
  markDirty();
  rebuildAnno();
  if (quiet) { return o; }
  selectById(o.id);
  const nodes: Record<string, AnnoNode> = nodeById;
  startEditText(nodes[o.id], true, undefined);
  return o;
}

export function addPreset(kind: string): void {
  const label = PRESETS[kind];
  if (!label) { return; }
  insertPresetText(label + '\n', false);
}
