// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 시트의 그림을 자동으로 배치하기. */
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
import { partUploadSeq } from './part-label';
import { partTextOf } from './part-memory';
import { partWith } from './part-pick';
import { partSplitPlan, splitPartSheets } from './part-split';
import { loadPreferredTextSize, normalizeRotation, sizeOrDefault } from './rules';
import { PART_LABELS, sanitizePart } from './saved-shape';
import { applySelection, deselect, nodeById, rebuildAnno } from './selection';
import { wiz } from './state';
import { toast } from './toast';

export function partTableTop(s) {
  const top = s && s.form && s.form.layout && s.form.layout.top;
  return (typeof top === 'number' && isFinite(top)) ? top : LAYOUT_DEFAULT.top;
}

/* 그림 놓는 칸(설계서 §3.2) — 시트 테두리(wizard.css .dws-outer-border: 40~1440, 굵기 3)의 안쪽 8px,
   위 테두리 아래 8px(11-03 체크리스트 머리칸을 지웠다 — headBottom 40), 아래 표 윗선(form.layout.top) 위 12px.
   쪽번호 칸(.dws-pagebox: 1374,40 66×49)과 켜진 발주 리스트 칸(.dws-orderbox: 1074,40 366×190)은 장애물로 피한다. */
export const PART_FRAME = { x0: 43, x1: 1437, headBottom: 40, pageBox: { x: 1374, y: 40, w: 66, h: 49 }, orderBox: { x: 1074, y: 40, w: 366, h: 190 } };
export const PART_BORDER = { x0: 40, y0: 40, x1: 1440, y1: 1000 }; // .dws-outer-border 바깥선 — 그대로 둔 그림이 밖에 있는지 본다

export function partObjRect(o) {
  const n = nodeById[o.id];
  if (!n) { return null; }
  const r = n.getClientRect();
  return { x: r.x, y: r.y, w: r.width, h: r.height };
}

/** 그림 놓는 칸 — 지금 시트와 나누기로 만들 새 시트(같은 머리칸·아래 표) 공용. */
function partArea(s) {
  const head = els.form ? els.form.querySelector('.dws-header') : null;
  const headBottom = (head && head.offsetHeight) ? head.offsetTop + head.offsetHeight : PART_FRAME.headBottom;
  return { x0: PART_FRAME.x0 + 8, y0: headBottom + 8, x1: PART_FRAME.x1 - 8, y1: partTableTop(s) - 12 };
}

/** 그림이 피할 양식 칸 — 쪽번호 칸, 시트 s 의 발주 리스트가 켜져 있으면 그 칸도. */
export function partFormBoxes(s) {
  const on = !!(s && s.form && s.form.order_list_on === '1');
  return on ? [PART_FRAME.pageBox, PART_FRAME.orderBox] : [PART_FRAME.pageBox];
}

function partPad(r) { return { x: r.x - 8, y: r.y - 8, w: r.w + 16, h: r.h + 16 }; }

/** 그림 한 장 → 자동 배치 입력(order = FomsPartArrange.order 결과). */
export function partItem(o, order) {
  return { id: o.id, nw: o.natural_w || o.w, nh: o.natural_h || o.h, order: order[o.id], tx: partTextOf(o),
    label: (o.part && o.part.label) || PART_LABELS[PART_LABELS.length - 1] };
}

/** 자동 배치 입력 — 놓을 그림(잠기지 않고 돌리지 않은 그림)·놓는 칸·장애물(글자·도형·잠긴 그림·쪽번호 칸)·자재표 자리.
    skipped = 잠그거나 돌려서 그대로 둔 그림 수, outside = 그중 테두리 밖에 있는 그림 id(배치 뒤 골라 보여 준다). */
export function partArrangePlan(s) {
  let A = window.FomsPartArrange, B = PART_BORDER, area = partArea(s), imgs = [], boms = [], skipped = 0, outside = [];
  const obstacles = partFormBoxes(s).map(partPad);
  (s.objects || []).forEach(function (o) {
    if (o.type === 'image' && !o.locked && !normalizeRotation(o.rotation)) { imgs.push(o); return; }
    const r = partObjRect(o);
    if (o.type === 'image') { skipped += 1; }
    if (!r) { return; }
    if (o.type === 'image' && (r.x < B.x0 || r.y < B.y0 || r.x + r.w > B.x1 || r.y + r.h > B.y1)) { outside.push(o.id); }
    obstacles.push(partPad(r));
    if (o.type === 'text' && A.isBomText(o.text)) { boms.push({ x: r.x, y: r.y, w: r.w, h: r.h, line: sizeOrDefault(o.size) * 1.25 }); }
  });
  const order = A.order(imgs, partUploadSeq);
  return { items: imgs.map(function (o) { return partItem(o, order); }), area: area, obstacles: obstacles,
    reserve: A.bomZone(boms, area), skipped: skipped, outside: outside };
}

/** 새 시트(자리표만 있는 빈 시트) 칸 — 나누기 계획용. 자리표는 seedPresetObjects 자리·두 줄 높이로 어림한다. */
export function partFreshPlan(s) {
  const A = window.FomsPartArrange, area = partArea(s), seeds = A.seedRects(seedPresetObjects(), loadPreferredTextSize());
  return { area: area, obstacles: partFormBoxes(s).map(partPad).concat(seeds.map(partPad)), reserve: A.bomZone(seeds, area) };
}

/** V2 % 기준(v1Baseline)의 빈 시트 — 11-03 전 V1 양식(체크리스트 머리 아래 · 자리표 y=120 오른쪽 끝 · 쪽번호 칸만)으로 잰다.
    체크리스트를 지우고 발주 리스트 칸을 넣어도 V2 의 % · 틀 고르기 · 나누기 권함이 흔들리지 않게. */
export function partBasePlan(s) {
  const A = window.FomsPartArrange, kinds = Object.keys(PRESETS);
  const area = { x0: PART_FRAME.x0 + 8, y0: 95 + 8, x1: PART_FRAME.x1 - 8, y1: partTableTop(s) - 12 };
  const seeds = A.seedRects(seedPresetObjects().map(function (o, i) {
    o.x = PRESET_RIGHT_EDGE - PRESET_SEED_LAST_W - (kinds.length - 1 - i) * PRESET_SEED_GAP;
    o.y = PRESET_SEED_Y;
    return o;
  }), loadPreferredTextSize());
  return { area: area, obstacles: [partPad(PART_FRAME.pageBox)].concat(seeds.map(partPad)), reserve: A.bomZone(seeds, area) };
}

/** 배치 알림 — 30초가 지나 이름 없이 놓은 그림이 있으면 '크기대로 놓았다'고 따로 알린다(종류가 오면 다시 놓는다). */
function partArrangedText(batch) {
  const late = batch ? batch.late : 0;
  if (!(late > 0)) { return '종류에 맞춰 배치했습니다 (되돌리기 Ctrl+Z)'; }
  return (late >= batch.ids.length ? '' : '그림 ' + late + '장은 ') + '종류를 아직 몰라 크기대로 놓았어요 — 종류가 오면 다시 놓을게요';
}

/** 잠기지 않은 그림을 종류에 맞춰 놓는다(part-layout.js). 글자·도형·잠긴 그림은 비켜 가고 자재표 자리는 비워 둔다.
    치수 글자가 8px 밑으로 작아지면 그대로 넣지 않고 묻는다. 실행 취소 한 번이면 배치 전으로. */
export function autoArrangeImages(fromUpload, batch, lateMsg) {
  if (UI === 'v2') { emitCore('arrange', { fromUpload: !!fromUpload }); return; }   // V2 는 칸 배치(v2-shell.js)
  const s = currentSheet();
  if (!canSave || !s || !window.FomsPartLayout || !window.FomsPartArrange) { return; }
  const plan = partArrangePlan(s);
  if (!plan.items.length) { if (!fromUpload) { toast('배치할 그림이 없습니다.'); } return; }
  const res = window.FomsPartLayout.arrange(plan.items, plan.area, plan.obstacles, { reserve: plan.reserve });
  if (!res.placed.length) { toast('그림을 놓을 빈자리가 없습니다 — 글자나 도형을 옮겨 자리를 만들어 주세요.'); return; }
  if (!res.crowded) { applyPartArrangement(s, res, batch, lateMsg || partArrangedText(batch), plan); return; }
  if (batch && batch.late > 0) {   // 30초가 지나 이름 없이 놓으려는데 글자가 작다 — 아직 묻지 않고 늦은 이름을 기다린다
    batch.waiting = window.FomsPartArrange.signature(s.objects);
    toast('그림 종류를 아직 알아보는 중이에요 — 다 알아보면 배치할게요');
    return;
  }
  askCrowdedArrange(s, res, batch, plan);
}

/** 글자(또는 현장 사진 높이)를 지킬 수 없을 때 — '나중에(겹친 채 두기)' / '그래도 이 시트에' / '시트 N장으로 나누기'(part-split.js).
    나누기는 마법사가 새 시트를 만들어 그림을 옮기고 시트마다 다시 배치한다 — 되돌리기는 이 시트에서 한 번(partSplitUndone).
    창 글에는 돌리거나 잠가 그대로 둘 그림 수도 적는다(실화면 V3). */
function askCrowdedArrange(s, res, batch, plan) {
  const A = window.FomsPartArrange, room = 10 - wiz.state.sheets.length, split = partSplitPlan(s, plan, room);
  const n = split ? split.sheets.length : 0, photo = res.why === 'photo';   // 글자는 되고 현장 사진만 작아질 때(part-layout.js)
  const buttons = [{ id: null, label: '나중에 (겹친 채 두기)' }, { id: 'keep', label: '그래도 이 시트에', primary: n < 2 }];
  if (n >= 2) { buttons.push({ id: 'split', label: '시트 ' + n + '장으로 나누기', primary: true }); }
  const lines = A.crowdedLines(res.minText, split, { room: room, skipped: plan.skipped, photo: photo ? res.photo : null,
    photoMin: window.FomsPartLayout.PHOTO_MIN });
  deselect();
  A.ask({ title: photo ? '그림이 많아 사진이 작아져요' : '그림이 많아 글자가 작아져요', lines: lines, buttons: buttons }).then(function (choice) {
    if (currentSheet() !== s) { return; }
    if (choice === 'split') { splitPartSheets(s, batch); return; }
    if (choice !== 'keep') { toast('겹친 채 두었어요 — 위의 [자동 배치]로 언제든 다시 정리할 수 있어요'); return; }
    const again = partArrangePlan(s);   // 묻는 사이 늦게 온 이름까지 넣어 다시 계산한다
    const r2 = window.FomsPartLayout.arrange(again.items, again.area, again.obstacles, { reserve: again.reserve });
    if (r2.placed.length) { applyPartArrangement(s, r2, batch, A.keptText(r2), again); }
  });
}

/** 계산한 자리를 시트에 넣는다(되돌리기 한 번). 돌리거나 잠가서 그대로 둔 그림은 알리고, 테두리 밖에 있으면 골라 보여 준다.
    부품·서랍으로 짐작했지만 크기가 같아 짝 자리에 놓은 AI 이름표 그림(res.guess)은 숫자키로 굳히라고 알린다. */
function applyPartArrangement(s, res, batch, msg, plan) {
  const A = window.FomsPartArrange, guess = res.guess || {};
  recordUndo();
  partPlace(s, res);
  if (batch) { batch.arranged = A.signature(s.objects); }
  markDirty();
  deselect();   // 마지막 그림이 선택된 채 남아 도구 막대가 자리표를 가리지 않게
  rebuildAnno();
  if (window.FomsPartBadges) { window.FomsPartBadges.refresh(); }
  const out = plan ? plan.outside.filter(function (id) { return !!nodeById[id]; }) : [];
  if (out.length) { wiz.selectedIds = out; applySelection(); }
  const guessed = Object.keys(guess).filter(function (id) { const o = findObj(id); return !!(o && o.part && o.part.src !== 'user'); });
  toast(msg + (plan ? A.skippedNote(plan.skipped, out.length) : '') + A.guessNote(guessed.map(function (id) { return guess[id]; })));
}

/** 계산한 자리를 시트 객체에 넣는다(지금 시트·새 시트 공용). 놓은 자리는 part.arr 로 남겨 사람이 옮긴 거리를 나중에 잰다(§3.2).
    그림은 놓은 순서로(다시 [자동 배치] 해도 같은 순서), 그림 아래 깔린 글자(자재표)는 그림 위로 — 저장 순서도 같다. */
export function partPlace(s, res) {
  const byId = {};
  if (s.form && s.form.v2_layout) { delete s.form.v2_layout; }   // V1 배치가 그림을 다시 놓았다 — V2 칸 머리는 '정리하기' 전까지 숨는다
  (s.objects || []).forEach(function (o) { byId[o.id] = o; });
  res.placed.forEach(function (p) {
    const o = byId[p.id];
    if (!o) { return; }
    o.x = p.x; o.y = p.y; o.w = p.w; o.h = p.h;
    if (o.part) { o.part = sanitizePart(partWith(o.part, { arr: [p.x, p.y, p.w, p.h] })) || o.part; }
  });
  s.objects = window.FomsPartArrange.reorder(s.objects, res.placed.map(function (p) { return p.id; }));
}

/* 자동 배치 자리(part.arr)에 그대로 있던 그림은 잘라도 '손으로 옮긴 고정'이 되지 않게 새 크기를 자리로 남긴다(V2 v2-slots moved 와 같은 허용 폭) */
export function laidAtSlot(o) {
  const arr = o.part && o.part.arr, tol = window.FomsV2Slots ? window.FomsV2Slots.MOVE_TOL : 1;
  return !!(arr && arr.length === 4) && [o.x, o.y, o.w, o.h].every(function (v, i) { return Math.abs(arr[i] - v) <= tol; });
}
