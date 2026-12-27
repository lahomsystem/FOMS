// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 종류 이름표와 숫자 단축키로 종류 고르기. */
import { markDirty } from './backup';
import { STAGE_H, STAGE_W } from './config';
import { emitCore } from './core-events';
import { els } from './els';
import { currentSheet, findObj, recordUndo } from './history';
import { canSave } from './load';
import { zoom } from './menus';
import { syncImageToolbar } from './mini-toolbar';
import { partFormBoxes, partTableTop } from './part-arrange';
import { partCheckModel } from './part-label';
import { initPartMemory, memoryAfterUserLabel, memoryLabelsChanged } from './part-memory';
import { PART_LABELS, sanitizePart } from './saved-shape';
import { nodeById, selectById } from './selection';
import { wiz } from './state';
import { toast } from './toast';

/** 그림 이름 딱지·앱바 미분류 칩(part-badges.js) 연결 — 딱지 층은 줌이 걸린 스테이지 안에 둔다. */
function initPartBadges() {
  partCheckModel();   // 모델이 이 브라우저에 있는지 미리 물어 둔다(첫 올림 때 진행 칩 글이 바뀌며 깜빡이지 않게 — V1)
  if (!window.FomsPartBadges || !els.stage) { return; }
  window.FomsPartBadges.init({
    host: els.stage,
    scroller: els.canvas,
    anchor: els.saveStatus,
    getSheet: currentSheet,
    nodeFor: function (id) { return nodeById[id] || null; },
    threshold: partThreshold,
    canSave: function () { return canSave; },
    select: function (id) { selectById(id); },
    selectedId: function () { return wiz.selected; },
    zoom: function () { return zoom; },
    soloId: function () { return wiz.selectedIds.length === 1 ? wiz.selected : null; },   // 미니 막대가 뜬 그림 — 딱지를 숨긴다
    zones: partBadgeZones
  });
}

/** 딱지가 덮지 않을 양식 칸(스테이지 좌표) — 쪽번호 칸 · 켜진 발주 리스트 칸 · 아래 표(11-03 체크리스트 머리칸은 지웠다). */
function partBadgeZones() {
  const s = currentSheet();
  return partFormBoxes(s).map(function (b) { return { x: b.x, y: b.y, w: b.w, h: b.h }; }).concat([{ x: 0, y: partTableTop(s), w: STAGE_W, h: STAGE_H }]);
}

function initPartSelect() {
  initPartBadges();
  initPartMemory();
  if (!els.mtPart || els.mtPart.options.length) { return; }
  // 숫자키를 글자 치기·전체 선택과 가르는 기록(partDigitBlocked) — 어디든 누르면(그림 고르기·끌어 고르기) 지운다
  document.addEventListener('keydown', notePartTyping, true);
  document.addEventListener('pointerdown', function () { partTypedAt = 0; partAllSig = ''; }, true);
  const none = document.createElement('option');
  none.value = '';
  none.textContent = '종류 —';
  none.disabled = true;
  els.mtPart.appendChild(none);
  PART_LABELS.forEach(function (label, i) {
    const opt = document.createElement('option');
    opt.value = label;
    opt.textContent = (i < 9 ? (i + 1) + ' ' : (i === PART_LABELS.length - 1 ? '0 ' : '')) + label;
    els.mtPart.appendChild(opt);
  });
  els.mtPart.addEventListener('change', function () {
    if (wiz.selected) { setPartLabel(wiz.selected, els.mtPart.value); }
    els.mtPart.blur();   // 포커스를 캔버스로 돌려 숫자키·Delete 단축키가 다시 먹게
  });
  // 종류 칸 옆: 짧은 글('AI 72%' · '확인') + [맞음](= Enter — 숫자판 없는 펜슬 기기용). syncImageToolbar 가 채운다.
  els.mtPartNote = document.createElement('span');
  els.mtPartNote.className = 'dws-pbadge-hint';
  els.mtPartNote.hidden = true;
  els.mtPartOk = document.createElement('button');
  els.mtPartOk.type = 'button';
  els.mtPartOk.className = 'dws-mt-btn dws-pbadge-ok';
  els.mtPartOk.textContent = '맞음';
  els.mtPartOk.title = 'AI 짐작이 맞아요 (Enter) — 확인한 종류는 다음 AI 학습에 씁니다';
  els.mtPartOk.hidden = true;
  els.mtPartOk.addEventListener('click', function () {
    if (wiz.selected) { confirmPartLabel(wiz.selected); }
    els.mtPartOk.blur();   // Enter 가 이 단추를 다시 누르지 않게
  });
  els.mtPart.parentNode.insertBefore(els.mtPartOk, els.mtPart.nextSibling);
  els.mtPart.parentNode.insertBefore(els.mtPartNote, els.mtPart.nextSibling);
}

export function partThreshold() {
  return (window.FomsPartAI && window.FomsPartAI.threshold) ? window.FomsPartAI.threshold() : 0.5;
}

/** 이름 딱지·미분류 칩을 다음 그림 틀에 다시 그린다(part-badges.js) — 그림 이름이 바뀐 뒤마다 부른다. */
export function refreshPartBadges() { if (window.FomsPartBadges) { window.FomsPartBadges.refresh(); } }

/** 이름표 고치기 — 바꾸는 칸 말고 나머지 기록(AI 짐작 ai·conf·head 등)은 그대로 옮긴다. */
export function partWith(prev, patch) {
  const out = {};
  Object.keys(prev || {}).forEach(function (k) { out[k] = prev[k]; });
  Object.keys(patch).forEach(function (k) { out[k] = patch[k]; });
  return out;
}

/* 첫 수정 때 한 번만 '고친 종류는 학습에 쓰인다' 안내(이 브라우저에 기억, 저장 못 하면 이 창에서 한 번). */
const PART_TIP_KEY = 'foms.drawingWizard.partLearnTip';
let partTipShown = false;

function showPartLearnTip() {
  if (partTipShown) { return; }
  partTipShown = true;
  try {
    if (window.localStorage.getItem(PART_TIP_KEY) === '1') { return; }
    window.localStorage.setItem(PART_TIP_KEY, '1');
  } catch (e) { /* 사생활 보호 모드 등 — 이 창에서만 한 번 */ }
  toast('고친 종류는 다음 AI 학습에 쓰여요');
}

/** 사람이 종류를 고르거나 고친다 — AI 짐작(ai·conf·head)은 다시 가르칠 때 쓰려고 남긴다. */
export function setPartLabel(id, label) {
  const o = findObj(id);
  if (!canSave || !o || o.type !== 'image' || PART_LABELS.indexOf(label) < 0) { return; }
  if (o.part && o.part.src === 'user' && o.part.label === label) { return; }
  recordUndo();
  o.part = sanitizePart(partWith(o.part, { label: label, src: 'user' }));
  markDirty();
  syncImageToolbar(o);
  refreshPartBadges();
  showPartLearnTip();
  emitCore('labels', { id: id, by: 'user' });
  memoryAfterUserLabel(o, label);
}

/** 여러 장을 고른 채 숫자키 — 고른 그림 전부에 같은 종류(되돌리기 한 번). 돌려주는 값 = 고른 그림 수(0 = 그림 없음). */
export function setPartLabelMany(ids, label) {
  const B = window.FomsPartBadges;
  if (!canSave || !B || PART_LABELS.indexOf(label) < 0) { return 0; }
  const plan = B.multiLabelPlan(ids.map(findObj), label);
  if (!plan.count) { return 0; }
  if (plan.change.length) {
    recordUndo();
    plan.change.forEach(function (id) {
      const o = findObj(id);
      o.part = sanitizePart(partWith(o.part, { label: label, src: 'user' }));
    });
    markDirty();
    refreshPartBadges();
    emitCore('labels', { ids: plan.change.slice(), by: 'user' });
    memoryLabelsChanged();
  }
  toast(plan.text + (plan.change.length ? ' (되돌리기 Ctrl+Z)' : ''));
  showPartLearnTip();
  return plan.count;
}

/* 숫자키를 글자 치기·전체 선택과 가른다(사용성 재평가 QA3): 시트 이름 칸이 안 열린 채 Ctrl+A 뒤 이름('QA3 실험2 14장')을
   치자 그림 14장이 입체·내부 → 정면·도어 → … 로 잇달아 바뀌고 '사람 확인'(다음 학습 자료)으로 굳었다. */
const PART_TYPING_MS = 800;
let partTypedAt = 0; // 마지막으로 글자(숫자 말고)·띄어쓰기를 친 때 — 그림·화면을 누르면 0
let partAllSig = ''; // Ctrl+A 로 고른 전체 선택(정렬한 id) — 그림·화면을 누르면 ''
let partAllWarned = '';

function partSelectionSig() { return wiz.selectedIds.slice().sort().join('|'); }

/** 글자 치기 기록(문서 전체에서 먼저 듣는다) — 수정자 없는 글자·띄어쓰기·한글 자판 입력. 숫자는 세지 않는다. */
function notePartTyping(e) {
  if (e.ctrlKey || e.metaKey || e.altKey) { return; }
  const k = e.key || '';
  if ((k.length === 1 && !/^(Digit|Numpad)[0-9]$/.test(e.code || '')) || k === 'Process' || e.keyCode === 229) {
    partTypedAt = Date.now();
  }
}

/** Ctrl+A 바로 뒤 — 그 전체 선택 그대로면 숫자키로 한꺼번에 바꾸지 않는다. */
export function markPartSelectAll() { partAllSig = partSelectionSig(); partAllWarned = ''; }

/** 글자를 치는 중인가 — 0.8초 안에 글자를 쳤고 그 뒤 누른 곳이 없다. 숫자키·Enter(맞음)를 종류로 받지 않는다. */
export function partTyping() { return !!partTypedAt && Date.now() - partTypedAt < PART_TYPING_MS; }

/** 숫자키를 종류로 받지 않으면 true — 글자를 치는 중(섞인 숫자도 이어 친 글자로 본다)이거나
    Ctrl+A 전체 선택 그대로인 여러 장(바꿀 그림을 직접 고르라고 한 번만 알린다). */
export function partDigitBlocked(e) {
  if (partTyping()) { partTypedAt = Date.now(); return true; }
  if (wiz.selectedIds.length < 2 || !partAllSig || partAllSig !== partSelectionSig()) { return false; }
  e.preventDefault();
  if (partAllWarned !== partAllSig) {
    partAllWarned = partAllSig;
    toast('전체 선택(Ctrl+A)으로는 종류를 한꺼번에 바꾸지 않아요 — 바꿀 그림만 골라 주세요 (Shift+클릭·끌어서 고르기)');
  }
  return true;
}

/** Enter·[맞음] — AI 짐작이 맞다고 사람이 굳힌다(src:'user', 이름 그대로). 확인한 이름표는 다음 AI 학습 자료가 된다. */
export function confirmPartLabel(id) {
  const o = findObj(id);
  if (!canSave || !o || o.type !== 'image') { return; }
  const p = o.part;
  if (!p || p.label === PART_LABELS[PART_LABELS.length - 1]) { toast('종류를 숫자키 1~9로 골라 주세요'); return; }
  if (p.src === 'user') { toast('이미 확인한 종류예요 — 바꾸려면 숫자키 1~9'); return; }
  recordUndo();
  o.part = sanitizePart(partWith(p, { src: 'user' }));
  markDirty();
  syncImageToolbar(o);
  refreshPartBadges();
  toast('확인했어요 — 다음 학습에 씁니다');
}
