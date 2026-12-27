// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 그림 종류를 붙이고 AI 짐작을 받기. */
import { markDirty } from './backup';
import { UI } from './config';
import { emitCore } from './core-events';
import { currentSheet, findObj, recordUndo, undoStack } from './history';
import { syncImageToolbar } from './mini-toolbar';
import { autoArrangeImages } from './part-arrange';
import { applyKitchenPairs, memoryFollow } from './part-memory';
import { partThreshold, partWith } from './part-pick';
import { PART_LABELS, sanitizePart } from './saved-shape';
import { wiz } from './state';
import { toast } from './toast';

/** 종류 칸 옆 짧은 글·풍선 말(part-badges.js partHint). 스크립트가 없으면 풍선 말만. */
export function partHint(part) {
  const B = window.FomsPartBadges;
  if (B && B.partHint) { return B.partHint(part, partThreshold()); }
  const ai = !!(part && part.src === 'ai');
  return {
    kind: '', note: '', ok: ai && part.label !== PART_LABELS[PART_LABELS.length - 1],
    title: ai ? 'AI 짐작(확신 ' + Math.round((part.conf || 0) * 100) + '%) — 틀리면 숫자키 1~9, 맞으면 Enter'
      : '그림 종류 — 숫자키 1~9로 고르고 0은 미분류'
  };
}

/* ---- 그림 종류 이름표(part) · 자동 배치 — 설계: docs/plans/2026-10-23-drawing-part-label-feedback-spec.md ----
   분류는 part-ai.js(브라우저 안 AI), 배치 계산은 part-layout.js. 사람이 고른 이름표(src:user)는 AI 가 덮지 않는다. */
const PART_AI_TIMEOUT_MS = 30000;
export const partHatch = {}; // 그림 key → 빗금 세기(주방 짝 규칙용, 저장하지 않음)
export const partTextH = {}; // 그림 key → 치수 글자 높이(원본 픽셀, 0 = 모름) — 자동 배치용, 저장하지 않음
export const partUploadSeq = {}; // 그림 id → [올린 묶음 번호, 고른 파일 순서] — 자동 배치 순서용, 저장하지 않음
let partBatchNo = 0;
const partBusy = { done: 0, total: 0, held: 0 }; // 분류 진행(앱바 '그림 종류 알아보는 중 3/8') · held = 미리 센 묶음 장수
let partModelReady = false;
let partWarmAsked = false;

export function newPartBatch(n) {
  const s = currentSheet();
  const had = !!(s && (s.objects || []).some(function (o) { return o.type === 'image'; }));
  partBatchNo += 1;
  // late = 30초 안에 이름이 안 와서 이름 없이 넘긴 그림 수, arranged = 자동 배치 직후 그림 자리 지문,
  // waiting = 글자가 작아 배치를 미룬 때의 그림 자리 지문, snap = 이 묶음을 놓기 전 되돌리기 사본(한 번에 지우려고)
  return { no: partBatchNo, left: n, ids: [], hadImages: had, sheetId: s ? s.id : null, late: 0, lateNamed: false,
    arranged: null, waiting: null, snap: null, snapSheet: null };
}

/** 같이 올린 여러 장은 되돌리기 한 번에 함께 지운다 — 그 사이 다른 일을 했으면(이력 맨 위가 바뀜) 새로 남긴다.
    맨 위가 그 사본이면 다시 하기 칸은 이미 비어 있다(되돌리기를 하면 그 사본이 맨 위에서 빠진다). */
export function recordBatchUndo(batch) {
  const s = currentSheet();
  if (batch && batch.snap && batch.snapSheet === s.id && undoStack[undoStack.length - 1] === batch.snap) { return; }
  recordUndo();
  if (batch) { batch.snap = undoStack[undoStack.length - 1]; batch.snapSheet = s.id; }
}

export function finishPartBatch(batch, id) {
  if (!batch) { return; }
  if (!id) { partProgress(-1, 0, true); }   // 못 올린 그림은 진행 칩에 미리 센 장수에서 뺀다(I3)
  if (id) { batch.ids.push(id); }
  batch.left -= 1;
  if (UI === 'v2') {   // V2 는 묶음이 끝나면 칸 배치를 스스로 정한다(v2-shell.js)
    if (batch.left <= 0) { emitCore('batch', { ids: batch.ids.slice(), sheetId: batch.sheetId }); }
    return;
  }
  if (batch.left > 0 || batch.ids.length < 2) { return; }
  const s = currentSheet();
  if (!s || s.id !== batch.sheetId) { return; }
  if (batch.hadImages) { toast('여러 장을 올렸습니다 — 위의 [자동 배치]로 종류에 맞춰 정리할 수 있습니다.'); return; }
  autoArrangeImages(true, batch);
}

/** 분류 진행 칩(part-badges.js) — 모델을 내려받는 동안만 '모델 받는 중 0/8'. 이미 이 브라우저에 받아 둔 모델이면
    새로고침 뒤 준비하는 동안에도 '그림 종류 알아보는 중 0/8'(사용성 재평가 QA1·QA3). 없으면 조용히 넘어간다.
    마지막 실화면 확인: 모델이 있는지 답이 오기 전에는 글 없이 장수만(loading: null — V1 첫 올림에서 '알아보는 중 0/2' 가
    0.1초 뒤 '모델 받는 중 0/5' 로 바뀌었다), 같이 올린 묶음은 장수를 처음에 한 번에 센다(hold — V3 20장이 0/1→3/19). */
let partModelCached = null; // 모델이 이 브라우저에 있나(null = 아직 모름 → 칩은 장수만)
let partModelAsked = false;

/** 모델이 이 브라우저에 있는지 한 번 물어 둔다 — 페이지를 열 때(initPartBadges) 불러 첫 올림 전에 답을 받아 둔다. */
export function partCheckModel() {
  const ai = window.FomsPartAI;
  if (partModelAsked || !ai) { return; }
  partModelAsked = true;
  if (typeof ai.cached !== 'function') { partModelCached = true; return; }   // 물을 수 없으면 예전처럼 '알아보는 중'
  ai.cached().then(function (hit) { partModelCached = !!hit; partProgress(0, 0); }, function () { partModelCached = false; });
}

/** addTotal·addDone = 분류를 시작한·끝낸 장수. hold = 같이 올린 묶음 장수를 미리 센다(못 올린 그림은 -1 로 뺀다) —
    미리 센 장수가 남아 있으면 분류 시작은 거기서 꺼내 쓴다(분모가 처음부터 묶음 장수). */
export function partProgress(addTotal, addDone, hold) {
  const ai = window.FomsPartAI, B = window.FomsPartBadges;
  if (hold && (!ai || (addTotal < 0 && partBusy.held <= 0))) { return; }   // 분류를 안 하면 미리 세지도 않는다
  if (addTotal > 0 && !partModelReady && !partWarmAsked && ai && typeof ai.warm === 'function') {
    partWarmAsked = true;   // 모델 준비를 한 번만 지켜본다(실패하면 다음 그림 때 다시)
    ai.warm().then(function () { partModelReady = true; partProgress(0, 0); }, function () { partWarmAsked = false; });
  }
  partCheckModel();
  if (hold) { partBusy.held += addTotal; }
  else if (addTotal > 0 && partBusy.held > 0) { const take = Math.min(addTotal, partBusy.held); partBusy.held -= take; addTotal -= take; }
  partBusy.total += addTotal;
  partBusy.done += addDone;
  if (B && typeof B.progress === 'function') {
    B.progress(partBusy.done, partBusy.total, { loading: !partModelReady && (partModelCached === null ? null : !partModelCached) });
  }
  if (partBusy.done >= partBusy.total) { partBusy.done = 0; partBusy.total = 0; partBusy.held = 0; }
}

export function classifyPlacedImage(id, img, batch) {
  const ai = window.FomsPartAI;
  if (!ai) { finishPartBatch(batch, id); return; }
  let settled = false, late = false;
  partProgress(1, 0);
  const timer = setTimeout(function () {
    if (settled) { return; }
    settled = true; late = true;
    if (batch) { batch.late += 1; }
    finishPartBatch(batch, id);   // 30초가 지나면 이름 없이 먼저 놓는다 — 늦게 온 이름은 latePartName 이 받는다
  }, PART_AI_TIMEOUT_MS);
  ai.classify(img).then(function (res) { return memoryFollow(id, res); }).then(function (res) {
    partProgress(0, 1);
    const o = findObj(id);   // 그 사이 지워졌거나 다른 시트로 갔으면 건너뜀
    if (res && o && o.type === 'image' && !(o.part && o.part.src === 'user')) {
      o.part = sanitizePart(partWith(o.part, { label: res.label, src: 'ai', ai: res.ai, conf: res.conf, head: res.head }));
      markDirty();
      applyKitchenPairs(o, img);
      if (window.FomsPartMemory) { window.FomsPartMemory.remember(o, res); }   // 짝 규칙까지 거친 최종 이름표
      if (wiz.selected === id) { syncImageToolbar(o); }
      if (late && batch) { batch.lateNamed = true; }
      emitCore('labels', { id: id, by: 'ai', batch: !!batch, fam: res.fam || '', famConf: res.famConf || 0 });   // 칸 짐작은 V2 가 쓴다
    }
    if (!settled) { settled = true; clearTimeout(timer); finishPartBatch(batch, id); }
    else if (late && batch) { latePartName(batch); }
  });
}

/** 늦게 온 이름(설계서 §3.2): 이름 없이 놓은 뒤 사람이 그림을 안 건드렸으면 다시 배치, 건드렸으면 알리기만.
    30초 때 글자가 작아 배치를 미뤘으면(waiting) 이름이 다 오는 대로 배치한다(작으면 그때 묻는다). */
function latePartName(batch) {
  batch.late -= 1;
  if (batch.late > 0) { return; }
  const named = batch.lateNamed, waited = !batch.arranged && !!batch.waiting;
  batch.lateNamed = false;
  const s = currentSheet(), ref = batch.arranged || batch.waiting;
  if ((!named && !waited) || !ref || !s || s.id !== batch.sheetId || !window.FomsPartArrange) { return; }
  if (window.FomsPartArrange.signature(s.objects) === ref) {
    autoArrangeImages(true, batch, batch.arranged ? '종류가 늦게 와서 다시 배치했어요 · 되돌리기 Ctrl+Z' : '');
  } else {
    toast('종류가 늦게 왔어요 — 위의 [자동 배치]로 다시 정리할 수 있어요');
  }
}
