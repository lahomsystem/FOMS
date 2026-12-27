/** 시트의 그림을 종류에 맞춰 자동으로 배치하기. 놓을 자리는 `part/` 의 셈이 정하고, 여기서는 재어 넣고 옮긴다. */
import { ask, bomZone, crowdedLines, guessNote, isBomText, keptText, order, reorder, seedRects, signature, skippedNote,
  type Choice, type TextBox } from '../part/arrange';
import { refresh } from '../part/badges';
import { arrange, type Arranged } from '../part/layout';
import { PHOTO_MIN } from '../part/layout-context';
import type { Guess, LayoutPicture } from '../part/layout-groups';
import type { Area } from '../part/pack';
import type { SheetRoom } from '../part/split';
import { MOVE_TOL } from '../v2/slots';
import { markDirty } from './backup';
import {
  LAYOUT_DEFAULT,
  PRESETS,
  PRESET_RIGHT_EDGE,
  PRESET_SEED_GAP,
  PRESET_SEED_LAST_W,
  PRESET_SEED_Y,
  UI,
} from './config';
import { emitCore } from './core-events';
import { els } from './els';
import { currentSheet, findObj, recordUndo } from './history';
import { canSave } from './load';
import { seedPresetObjects } from './new-sheet';
import { partUploadSeq, type PartBatch } from './part-label';
import { partTextOf } from './part-memory';
import { partWith } from './part-pick';
import { partSplitPlan, splitPartSheets } from './part-split';
import { loadPreferredTextSize, normalizeRotation, sizeOrDefault } from './rules';
import { PART_LABELS, sanitizePart } from './saved-shape';
import { applySelection, deselect, nodeById, rebuildAnno } from './selection';
import { wiz } from './state';
import { toast } from './toast';
import type { Box, ImageObject, Sheet, SheetObject } from './types';

/** 자동 배치에 넣을 것. `outside` 는 그대로 둔 그림 가운데 테두리 밖에 있는 것의 id 다. */
export interface ArrangePlan extends SheetRoom {
  items: LayoutPicture[];
  /** 잠그거나 돌려서 그대로 둔 그림 수. */
  skipped: number;
  outside: string[];
}

export function partTableTop(s: Sheet | null | undefined): number {
  const top = s && s.form && s.form.layout && s.form.layout.top;
  return (typeof top === 'number' && isFinite(top)) ? top : LAYOUT_DEFAULT.top;
}

/* 그림을 놓는 칸. 시트 테두리(CSS 의 .dws-outer-border: 40~1440, 굵기 3) 안쪽 8px, 머리칸 아래 8px, 아래 표 윗선 위 12px 까지다.
   쪽번호 칸(.dws-pagebox)과 켜 둔 발주 리스트 칸(.dws-orderbox)은 비켜 간다. */
export const PART_FRAME = { x0: 43, x1: 1437, headBottom: 40, pageBox: { x: 1374, y: 40, w: 66, h: 49 }, orderBox: { x: 1074, y: 40, w: 366, h: 190 } };
export const PART_BORDER = { x0: 40, y0: 40, x1: 1440, y1: 1000 }; // 테두리 바깥선. 그대로 둔 그림이 밖에 있는지 볼 때 쓴다

/** 그림판에서 차지한 네모. 아직 그리지 않았으면 null 이다. */
export function partObjRect(o: SheetObject): Box | null {
  const n = nodeById[o.id];
  if (!n) { return null; }
  const r = n.getClientRect();
  return { x: r.x, y: r.y, w: r.width, h: r.height };
}

/** 그림을 놓는 칸. 나누기로 만들 새 시트도 머리칸과 아래 표가 같아 함께 쓴다. */
function partArea(s: Sheet): Area {
  const head = els.form ? els.form.querySelector<HTMLElement>('.dws-header') : null;
  const headBottom = (head && head.offsetHeight) ? head.offsetTop + head.offsetHeight : PART_FRAME.headBottom;
  return { x0: PART_FRAME.x0 + 8, y0: headBottom + 8, x1: PART_FRAME.x1 - 8, y1: partTableTop(s) - 12 };
}

/** 그림이 비켜 갈 양식 칸. 쪽번호 칸과, 켜 두었으면 발주 리스트 칸이다. */
export function partFormBoxes(s: Sheet | null | undefined): Box[] {
  const on = !!(s && s.form && s.form.order_list_on === '1');
  return on ? [PART_FRAME.pageBox, PART_FRAME.orderBox] : [PART_FRAME.pageBox];
}

function partPad(r: Box): Box { return { x: r.x - 8, y: r.y - 8, w: r.w + 16, h: r.h + 16 }; }

/** 그림 한 장을 자동 배치에 넣을 모양으로 바꾼다. `order` 는 그림 id 마다 놓을 순서다. */
export function partItem(o: ImageObject, order: Record<string, number>): LayoutPicture {
  return { id: o.id, nw: o.natural_w || o.w, nh: o.natural_h || o.h, order: order[o.id], tx: partTextOf(o),
    label: (o.part && o.part.label) || PART_LABELS[PART_LABELS.length - 1] };
}

/** 잠그거나 돌린 그림은 사람이 놓은 그대로 둔다. */
function canPlace(o: ImageObject): boolean { return !o.locked && !normalizeRotation(o.rotation); }

function isOutside(r: Box): boolean {
  const B = PART_BORDER;
  return r.x < B.x0 || r.y < B.y0 || r.x + r.w > B.x1 || r.y + r.h > B.y1;
}

/** 시트를 재어 자동 배치에 넣을 것을 만든다. 글자 · 도형 · 그대로 둘 그림 · 양식 칸은 비켜 가고, 자재표 자리는 비워 둔다. */
export function partArrangePlan(s: Sheet): ArrangePlan {
  const area = partArea(s), imgs: ImageObject[] = [], boms: TextBox[] = [], outside: string[] = [];
  const obstacles = partFormBoxes(s).map(partPad);
  let skipped = 0;
  (s.objects || []).forEach(function (o) {
    if (o.type === 'image' && canPlace(o)) { imgs.push(o); return; }
    if (o.type === 'image') { skipped += 1; }
    const r = partObjRect(o);
    if (!r) { return; }
    if (o.type === 'image' && isOutside(r)) { outside.push(o.id); }
    obstacles.push(partPad(r));
    if (o.type === 'text' && isBomText(o.text)) { boms.push({ x: r.x, y: r.y, w: r.w, h: r.h, line: sizeOrDefault(o.size) * 1.25 }); }
  });
  const places = order(imgs, partUploadSeq);
  return { items: imgs.map(function (o) { return partItem(o, places); }), area: area, obstacles: obstacles,
    reserve: bomZone(boms, area), skipped: skipped, outside: outside };
}

/** 나누기로 만들 새 시트의 칸. 아직 그리지 않은 자재 자리표는 크기를 어림한다. */
export function partFreshPlan(s: Sheet): SheetRoom {
  const area = partArea(s), seeds = seedRects(seedPresetObjects(), loadPreferredTextSize());
  return { area: area, obstacles: partFormBoxes(s).map(partPad).concat(seeds.map(partPad)), reserve: bomZone(seeds, area) };
}

/** v2 가 그림 크기를 % 로 견줄 때 기준으로 삼는 빈 시트의 칸. 머리 아래 체크리스트가 있고 자재 자리표가 오른쪽에 있던 예전 양식으로 잰다.
    양식이 바뀌어도 v2 의 % · 틀 고르기 · 나누기 권함이 흔들리지 않게 하려는 것이다. */
export function partBasePlan(s: Sheet): SheetRoom {
  const kinds = Object.keys(PRESETS);
  const area = { x0: PART_FRAME.x0 + 8, y0: 95 + 8, x1: PART_FRAME.x1 - 8, y1: partTableTop(s) - 12 };
  const seeds = seedRects(seedPresetObjects().map(function (o, i) {
    o.x = PRESET_RIGHT_EDGE - PRESET_SEED_LAST_W - (kinds.length - 1 - i) * PRESET_SEED_GAP;
    o.y = PRESET_SEED_Y;
    return o;
  }), loadPreferredTextSize());
  return { area: area, obstacles: [partPad(PART_FRAME.pageBox)].concat(seeds.map(partPad)), reserve: bomZone(seeds, area) };
}

/** 배치한 뒤의 알림. 이름을 기다리다 크기대로 놓은 그림이 있으면 따로 알린다. */
function partArrangedText(batch: PartBatch | null | undefined): string {
  if (!batch || !(batch.late > 0)) { return '종류에 맞춰 배치했습니다 (되돌리기 Ctrl+Z)'; }
  return (batch.late >= batch.ids.length ? '' : '그림 ' + batch.late + '장은 ') + '종류를 아직 몰라 크기대로 놓았어요 — 종류가 오면 다시 놓을게요';
}

/** 잠그지 않은 그림을 종류에 맞춰 놓는다. 치수 글자나 사진이 너무 작아지면 넣지 않고 묻는다. 되돌리기는 한 번이다.
    `fromUpload` 면 올린 뒤에 저절로 놓는 것이라, 놓을 그림이 없어도 알리지 않는다. */
export function autoArrangeImages(fromUpload: boolean, batch?: PartBatch | null, lateMsg?: string): void {
  if (UI === 'v2') { emitCore('arrange', { fromUpload: !!fromUpload }); return; }   // v2 는 칸 배치를 스스로 한다
  const s = currentSheet();
  if (!canSave || !s) { return; }
  const plan = partArrangePlan(s);
  if (plan.items.length) { arrangeOrAsk(s, plan, batch, lateMsg); }
  else if (!fromUpload) { toast('배치할 그림이 없습니다.', undefined); }
}

function arrangeOrAsk(s: Sheet, plan: ArrangePlan, batch: PartBatch | null | undefined, lateMsg: string | undefined): void {
  const res = arrange(plan.items, plan.area, plan.obstacles, { reserve: plan.reserve });
  if (!res.placed.length) { toast('그림을 놓을 빈자리가 없습니다 — 글자나 도형을 옮겨 자리를 만들어 주세요.', undefined); return; }
  if (res.crowded) { waitOrAsk(s, res, batch, plan); return; }
  applyPartArrangement(s, res, batch, lateMsg || partArrangedText(batch), plan);
}

/** 넣으면 너무 작아진다. 아직 오지 않은 이름이 있으면 묻지 않고 기다린다. 이름을 알면 덜 작아질 수 있다. */
function waitOrAsk(s: Sheet, res: Arranged, batch: PartBatch | null | undefined, plan: ArrangePlan): void {
  if (batch && batch.late > 0) {
    batch.waiting = signature(s.objects);
    toast('그림 종류를 아직 알아보는 중이에요 — 다 알아보면 배치할게요', undefined);
    return;
  }
  askCrowdedArrange(s, res, batch, plan);
}

/** 겹친 채 둘지, 작게라도 이 시트에 놓을지, 시트를 나눌지 묻는다. 돌리거나 잠가 그대로 둘 그림 수도 함께 적는다. */
function askCrowdedArrange(s: Sheet, res: Arranged, batch: PartBatch | null | undefined, plan: ArrangePlan): void {
  const room = 10 - wiz.state.sheets.length, split = partSplitPlan(s, plan, room);
  const n = split ? split.sheets.length : 0, isPhoto = res.why === 'photo';   // 글자는 되고 현장 사진만 작아질 때
  const buttons: Choice<'keep' | 'split' | null>[] = [{ id: null, label: '나중에 (겹친 채 두기)' }, { id: 'keep', label: '그래도 이 시트에', primary: n < 2 }];
  if (n >= 2) { buttons.push({ id: 'split', label: '시트 ' + n + '장으로 나누기', primary: true }); }
  const lines = crowdedLines(res.minText, split, { room: room, skipped: plan.skipped, photo: isPhoto ? res.photo : null, photoMin: PHOTO_MIN });
  deselect();
  ask({ title: isPhoto ? '그림이 많아 사진이 작아져요' : '그림이 많아 글자가 작아져요', lines: lines, buttons: buttons }).then(function (choice) {
    if (currentSheet() !== s) { return; }
    if (choice === 'split') { splitPartSheets(s, batch); return; }
    if (choice !== 'keep') { toast('겹친 채 두었어요 — 위의 [자동 배치]로 언제든 다시 정리할 수 있어요', undefined); return; }
    const again = partArrangePlan(s);   // 묻는 사이 늦게 온 이름까지 넣어 다시 계산한다
    const r2 = arrange(again.items, again.area, again.obstacles, { reserve: again.reserve });
    if (r2.placed.length) { applyPartArrangement(s, r2, batch, keptText(r2), again); }
  });
}

/** 계산한 자리를 시트에 넣고 알린다. 그대로 둔 그림이 테두리 밖에 있으면 골라 보여 준다. */
function applyPartArrangement(s: Sheet, res: Arranged, batch: PartBatch | null | undefined, msg: string, plan: ArrangePlan): void {
  recordUndo();
  partPlace(s, res);
  if (batch) { batch.arranged = signature(s.objects); }
  markDirty();
  deselect();   // 마지막 그림을 고른 채 두면 도구 막대가 자재 자리표를 가린다
  rebuildAnno();
  refresh();
  const out = selectOutside(plan);
  toast(msg + skippedNote(plan.skipped, out) + guessNote(guessedLabels(res.guess, findObj)), undefined);
}

/** 그대로 둔 그림 가운데 테두리 밖에 있는 것을 고르고 그 수를 준다. */
export function selectOutside(plan: ArrangePlan): number {
  const out = plan.outside.filter(function (id) { return !!nodeById[id]; });
  if (out.length) { wiz.selectedIds = out; applySelection(); }
  return out.length;
}

/** 부품이나 서랍으로 알았지만 크기가 같아 짝 자리에 놓은 그림의 짐작한 이름. 사람이 고른 그림은 뺀다. */
export function guessedLabels(guess: Guess, find: (id: string) => SheetObject | null | undefined): string[] {
  return Object.keys(guess).filter(function (id) {
    const o = find(id);
    return !!(o && o.type === 'image' && o.part && o.part.src !== 'user');
  }).map(function (id) { return guess[id]!; });
}

/** 계산한 자리를 시트에 적는다. 자리를 part.arr 에도 남겨, 나중에 사람이 옮겼는지 안다.
    그림은 놓은 순서로 겹치고, 그림에 깔린 글자(자재표)는 그림 위로 올린다. 저장 순서도 같다. */
export function partPlace(s: Sheet, res: Pick<Arranged, 'placed'>): void {
  const byId: Record<string, ImageObject> = {};
  if (s.form && s.form.v2_layout) { delete s.form.v2_layout; }   // v2 가 놓은 자리가 아니게 됐다. v2 의 칸 머리는 다시 정리할 때까지 숨는다
  (s.objects || []).forEach(function (o) { byId[o.id] = o as ImageObject; });   // 자리를 계산한 것은 모두 그림이다
  res.placed.forEach(function (p) {
    const o = byId[p.id];
    if (!o) { return; }
    o.x = p.x; o.y = p.y; o.w = p.w; o.h = p.h;
    if (o.part) { o.part = sanitizePart(partWith(o.part, { arr: [p.x, p.y, p.w, p.h] })) || o.part; }
  });
  s.objects = reorder(s.objects, res.placed.map(function (p) { return p.id; }));
}

/** 자동 배치가 놓은 자리에 그대로 있는 그림인가. 그런 그림은 잘라도 손으로 옮긴 것이 되지 않게, 자르는 쪽이 새 크기를 자리로 남긴다. */
export function laidAtSlot(o: ImageObject): boolean {
  const arr = o.part && o.part.arr, tol = UI === 'v2' ? MOVE_TOL : 1;
  return !!(arr && arr.length === 4) && [o.x, o.y, o.w, o.h].every(function (v, i) { return Math.abs(arr[i]! - v) <= tol; });
}
