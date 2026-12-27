/** 그림을 올린 뒤 종류를 AI 에 묻고, 답이 오면 이름표를 붙인다. 사람이 고른 이름표는 덮지 않는다. */
import { cached, classify, warm, type PartGuess } from '../part/ai';
import { signature, type UploadSeq } from '../part/arrange';
import { progress } from '../part/badges';
import { remember } from '../part/memory';
import { markDirty } from './backup';
import { UI } from './config';
import { emitCore } from './core-events';
import { currentSheet, findObj, recordUndo, undoStack } from './history';
import { syncImageToolbar } from './mini-toolbar';
import { autoArrangeImages } from './part-arrange';
import { applyKitchenPairs, memoryFollow } from './part-memory';
import { partWith } from './part-pick';
import { sanitizePart } from './saved-shape';
import { wiz } from './state';
import { toast } from './toast';
import type { UndoStep } from './types';

/** 같이 올린 여러 장. */
export interface PartBatch {
  no: number;
  /** 아직 끝나지 않은 장수. */
  left: number;
  /** 시트에 놓은 그림. */
  ids: string[];
  /** 올리기 전부터 시트에 그림이 있었다. */
  hadImages: boolean;
  sheetId: string | null;
  /** 30초 안에 이름이 오지 않아 이름 없이 넘긴 장수. */
  late: number;
  /** 그 뒤에 이름이 온 것이 있다. */
  lateNamed: boolean;
  /** 자동 배치 직후의 그림 자리 지문. */
  arranged: string | null;
  /** 글자가 작아 배치를 미룬 때의 그림 자리 지문. */
  waiting: string | null;
  /** 이 묶음을 놓기 전의 되돌리기 사본. 한 번에 지우려고 든다. */
  snap: UndoStep | null;
  snapSheet: string | null;
}

const PART_AI_TIMEOUT_MS = 30000;
/* 아래 셋은 저장하지 않는다. */
export const partHatch: Record<string, number> = {}; // 그림 key → 빗금 세기. 주방 짝 규칙이 쓴다
export const partTextH: Record<string, number> = {}; // 그림 key → 치수 글자 높이(원본 픽셀, 0 이면 모름). 자동 배치가 쓴다
export const partUploadSeq: UploadSeq = {}; // 그림 id → [올린 묶음 번호, 고른 파일 순서]. 자동 배치가 이 순서로 놓는다
let partBatchNo = 0;
const partBusy = { done: 0, total: 0, held: 0 }; // 몇 장까지 알아봤나. held 는 미리 세어 둔 묶음에서 아직 시작하지 않은 장수
let partModelReady = false;
let partWarmAsked = false;

export function newPartBatch(n: number): PartBatch {
  const s = currentSheet();
  const had = !!(s && (s.objects || []).some(function (o) { return o.type === 'image'; }));
  partBatchNo += 1;
  return { no: partBatchNo, left: n, ids: [], hadImages: had, sheetId: s ? s.id : null, late: 0, lateNamed: false,
    arranged: null, waiting: null, snap: null, snapSheet: null };
}

/** 같이 올린 여러 장은 되돌리기 한 번에 함께 지운다. 그 사이 다른 일을 해서 이력 맨 위가 바뀌었으면 새로 남긴다.
    맨 위가 그 사본이면 다시 하기 칸은 이미 비어 있다(되돌리기를 하면 그 사본이 맨 위에서 빠진다). */
export function recordBatchUndo(batch: PartBatch | null): void {
  const s = currentSheet()!;
  if (batch && batch.snap && batch.snapSheet === s.id && undoStack[undoStack.length - 1] === batch.snap) { return; }
  recordUndo();
  if (batch) { batch.snap = undoStack[undoStack.length - 1]!; batch.snapSheet = s.id; }
}

/** 묶음의 한 장이 끝났다. 놓지 못한 그림은 `id` 가 null 이다. */
export function finishPartBatch(batch: PartBatch | null, id: string | null): void {
  if (!batch) { return; }
  if (!id) { partProgress(-1, 0, true); }   // 못 올린 그림은 미리 센 장수에서 뺀다
  if (id) { batch.ids.push(id); }
  batch.left -= 1;
  if (batch.left > 0) { return; }
  if (UI === 'v2') { emitCore('batch', { ids: batch.ids.slice(), sheetId: batch.sheetId }); }   // v2 는 칸 배치를 스스로 정한다
  else { arrangeBatch(batch); }
}

/** 다 올린 묶음을 자동으로 놓는다. 시트에 그림이 이미 있었으면 옮기지 않고 알리기만 한다. */
function arrangeBatch(batch: PartBatch): void {
  if (batch.ids.length < 2) { return; }
  const s = currentSheet();
  if (!s || s.id !== batch.sheetId) { return; }
  if (batch.hadImages) { toast('여러 장을 올렸습니다 — 위의 [자동 배치]로 종류에 맞춰 정리할 수 있습니다.', undefined); return; }
  autoArrangeImages(true, batch);
}

/* ---- 몇 장까지 알아봤는지 알리기 ---- */

/* 모델을 내려받는 동안만 '모델 받는 중' 이라 적는다. 이미 받아 둔 모델이면 준비하는 동안에도 '알아보는 중' 이다.
   받아 두었는지 아직 모르면 장수만 적는다. 글을 먼저 적으면 답이 온 뒤 바뀌며 깜빡인다. */
let partModelCached: boolean | null = null; // 모델이 이 브라우저에 있나. null 이면 아직 모른다
let partModelAsked = false;

/** 모델이 이 브라우저에 있는지 한 번 물어 둔다. 화면을 열 때 불러, 첫 그림을 올리기 전에 답을 받아 둔다. */
export function partCheckModel(): void {
  if (partModelAsked) { return; }
  partModelAsked = true;
  cached().then(function (hit) { partModelCached = !!hit; partProgress(0, 0); }, function () { partModelCached = false; });
}

/** 모델 준비를 한 번만 지켜본다. 실패하면 다음 그림 때 다시 한다. */
function watchModel(): void {
  if (partModelReady || partWarmAsked) { return; }
  partWarmAsked = true;
  warm().then(function () { partModelReady = true; partProgress(0, 0); }, function () { partWarmAsked = false; });
}

/** 알아보기를 시작한 장수와 끝낸 장수를 더한다. `hold` 면 같이 올린 묶음의 장수를 미리 센다(못 올린 그림은 -1 로 뺀다).
    미리 센 장수가 남아 있으면 시작한 장수를 거기서 꺼내 쓴다. 그래야 모두 몇 장인지가 처음부터 맞는다. */
export function partProgress(addTotal: number, addDone: number, hold?: boolean): void {
  if (hold && addTotal < 0 && partBusy.held <= 0) { return; }
  if (addTotal > 0) { watchModel(); }
  partCheckModel();
  if (hold) { partBusy.held += addTotal; }
  else if (addTotal > 0) { addTotal -= takeHeld(addTotal); }
  partBusy.total += addTotal;
  partBusy.done += addDone;
  progress(partBusy.done, partBusy.total, { loading: isModelLoading() });
  if (partBusy.done >= partBusy.total) { partBusy.done = 0; partBusy.total = 0; partBusy.held = 0; }
}

/** 모델을 내려받는 중인가. 아직 모르면 null 이다. */
function isModelLoading(): boolean | null {
  if (partModelReady) { return false; }
  return partModelCached === null ? null : !partModelCached;
}

/** 미리 세어 둔 장수에서 꺼낸다. 꺼낸 만큼을 돌려준다. */
function takeHeld(n: number): number {
  const take = Math.min(n, Math.max(0, partBusy.held));
  partBusy.held -= take;
  return take;
}

/* ---- 종류 묻기 ---- */

/** 놓은 그림의 종류를 묻는다. 30초가 지나면 이름 없이 먼저 놓고, 늦게 온 이름은 `latePartName` 이 받는다. */
export function classifyPlacedImage(id: string, img: HTMLImageElement, batch: PartBatch | null): void {
  let settled = false, late = false;
  partProgress(1, 0);
  const timer = setTimeout(function () {
    if (settled) { return; }
    settled = true; late = true;
    if (batch) { batch.late += 1; }
    finishPartBatch(batch, id);
  }, PART_AI_TIMEOUT_MS);
  classify(img).then(function (res) { return memoryFollow(id, res); }).then(function (res) {
    partProgress(0, 1);
    if (res && takeGuess(id, res, img, !!batch) && late && batch) { batch.lateNamed = true; }
    if (!settled) { settled = true; clearTimeout(timer); finishPartBatch(batch, id); }
    else if (late && batch) { latePartName(batch); }
  });
}

/** AI 가 고른 종류를 그림에 붙인다. 그 사이 지웠거나 다른 시트로 갔거나 사람이 이름을 골랐으면 붙이지 않고 거짓을 준다. */
function takeGuess(id: string, res: PartGuess, img: HTMLImageElement, isBatch: boolean): boolean {
  const o = findObj(id);
  if (!o || o.type !== 'image' || (o.part && o.part.src === 'user')) { return false; }
  o.part = sanitizePart(partWith(o.part, { label: res.label, src: 'ai', ai: res.ai, conf: res.conf, head: res.head }))!;
  markDirty();
  applyKitchenPairs(o, img);
  remember(o, res);   // 짝 규칙까지 거친 이름표를 남긴다
  if (wiz.selected === o.id) { syncImageToolbar(o); }
  emitCore('labels', { id: o.id, by: 'ai', batch: isBatch, fam: res.fam || '', famConf: res.famConf || 0 });   // 칸 짐작(fam)은 v2 가 쓴다
  return true;
}

/** 늦은 이름이 하나 왔다. 이 묶음의 이름이 다 오면 다시 놓는다. 글자가 작아 배치를 미뤄 두었으면 새 이름이 없어도 이때 놓는다. */
function latePartName(batch: PartBatch): void {
  batch.late -= 1;
  if (batch.late > 0) { return; }
  const isNamed = batch.lateNamed, isWaiting = !batch.arranged && !!batch.waiting;
  batch.lateNamed = false;
  if (isNamed || isWaiting) { arrangeLate(batch); }
}

/** 그 사이 사람이 그림을 건드리지 않았으면 다시 놓고, 건드렸으면 알리기만 한다. */
function arrangeLate(batch: PartBatch): void {
  const s = currentSheet(), ref = batch.arranged || batch.waiting;
  if (!ref || !s || s.id !== batch.sheetId) { return; }
  if (signature(s.objects) === ref) {
    autoArrangeImages(true, batch, batch.arranged ? '종류가 늦게 와서 다시 배치했어요 · 되돌리기 Ctrl+Z' : '');
  } else {
    toast('종류가 늦게 왔어요 — 위의 [자동 배치]로 다시 정리할 수 있어요', undefined);
  }
}
