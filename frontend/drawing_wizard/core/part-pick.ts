/** 그림의 종류를 사람이 고르기. 종류 칸 · 숫자 단축키 · [맞음] 단추가 쓴다. */
import { el } from '../el';
import { threshold } from '../part/ai';
import { multiLabelPlan } from '../part/badge-text';
import * as badges from '../part/badges';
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
import type { Box, ImageObject, Part, PartLabel, SheetObject } from './types';

/** 그림의 종류 딱지와 위쪽 띠의 미분류 칩을 잇는다. 딱지는 배율이 걸린 스테이지 안에 둔다. */
function initPartBadges(): void {
  partCheckModel();   // 첫 그림을 올릴 때 칩의 글이 바뀌며 깜빡이지 않게 미리 물어 둔다
  if (!els.stage) { return; }
  badges.init({
    host: els.stage,
    scroller: els.canvas,
    anchor: els.saveStatus,
    getSheet: function () { return currentSheet() || null; },
    nodeFor: function (id) { return nodeById[id] || null; },
    threshold: partThreshold,
    canSave: function () { return canSave; },
    select: function (id) { selectById(id); },
    selectedId: function () { return wiz.selected; },
    zoom: function () { return zoom; },
    soloId: function () { return wiz.selectedIds.length === 1 ? wiz.selected : null; },   // 미니 막대가 뜬 그림은 딱지를 숨긴다
    zones: partBadgeZones
  });
}

/** 딱지가 덮지 않을 양식 칸. 쪽번호 · 켜 둔 발주 리스트 · 아래 표다. */
function partBadgeZones(): Box[] {
  const s = currentSheet();
  return [...partFormBoxes(s), { x: 0, y: partTableTop(s), w: STAGE_W, h: STAGE_H }];
}

/** 종류 고르는 칸을 채우고 듣기를 건다. 딱지와 기억도 함께 켠다. */
export function initPartSelect(): void {
  initPartBadges();
  initPartMemory();
  if (!els.mtPart || els.mtPart.options.length) { return; }
  // 숫자키를 글자 치기 · 전체 선택과 가르려고(partDigitBlocked) 적어 둔다. 어디든 누르면 지운다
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
    if (wiz.selected) { setPartLabel(wiz.selected, els.mtPart.value as PartLabel); }
    els.mtPart.blur();   // 숫자키 · Delete 단축키가 다시 듣게 한다
  });
  addPartNote();
}

/** 종류 칸 옆에 짧은 글과 [맞음] 단추를 둔다. 단추는 글쇠판이 없는 펜슬 기기에서 Enter 를 대신한다. `syncImageToolbar` 가 채운다. */
function addPartNote(): void {
  const note = els.mtPartNote = el('span', 'dws-pbadge-hint');
  note.hidden = true;
  const ok = els.mtPartOk = el('button', 'dws-mt-btn dws-pbadge-ok', '맞음');
  ok.type = 'button';
  ok.title = 'AI 짐작이 맞아요 (Enter) — 확인한 종류는 다음 AI 학습에 씁니다';
  ok.hidden = true;
  ok.addEventListener('click', function () {
    if (wiz.selected) { confirmPartLabel(wiz.selected); }
    ok.blur();   // Enter 가 이 단추를 다시 누르지 않게
  });
  els.mtPart.after(note, ok);
}

/** AI 짐작을 믿는 가장 낮은 확신. */
export function partThreshold(): number { return threshold(); }

/** 딱지와 미분류 칩을 다음 그림 틀에 다시 그린다. 종류가 바뀐 뒤마다 부른다. */
export function refreshPartBadges(): void { badges.refresh(); }

/** 이름표에서 `patch` 의 칸만 바꾼 것을 준다. AI 짐작 같은 나머지 기록은 그대로 옮긴다. */
export function partWith(prev: Part | undefined, patch: Partial<Part>): Partial<Part> { return { ...prev, ...patch }; }

/* 처음 고칠 때 한 번만 알린다. 이 브라우저에 적어 두고, 적지 못하면 이 창에서만 한 번이다. */
const PART_TIP_KEY = 'foms.drawingWizard.partLearnTip';
let partTipShown = false;

function showPartLearnTip(): void {
  if (partTipShown) { return; }
  partTipShown = true;
  try {
    if (window.localStorage.getItem(PART_TIP_KEY) === '1') { return; }
    window.localStorage.setItem(PART_TIP_KEY, '1');
  } catch (e) { /* 사생활 보호 모드 따위. 이 창에서만 한 번 알린다 */ }
  toast('고친 종류는 다음 AI 학습에 쓰여요', undefined);
}

/** 사람이 종류를 고르거나 고친다. AI 짐작은 다시 가르칠 때 쓰려고 남긴다. */
export function setPartLabel(id: string, label: PartLabel): void {
  const o = findObj(id);
  if (!canSave || !o || o.type !== 'image' || PART_LABELS.indexOf(label) < 0) { return; }
  if (o.part && o.part.src === 'user' && o.part.label === label) { return; }
  recordUndo();
  o.part = sanitizePart(partWith(o.part, { label: label, src: 'user' }))!;
  markDirty();
  syncImageToolbar(o);
  refreshPartBadges();
  showPartLearnTip();
  emitCore('labels', { id: id, by: 'user' });
  memoryAfterUserLabel(o, label);
}

/** 고른 그림 모두에 같은 종류를 붙인다. 되돌리기는 한 번이다. 고른 것 가운데 그림이 몇 장인지 돌려준다. */
export function setPartLabelMany(ids: string[], label: PartLabel): number {
  if (!canSave || PART_LABELS.indexOf(label) < 0) { return 0; }
  const plan = multiLabelPlan(ids.map(findObj).filter(function (o): o is SheetObject { return !!o; }), label);
  if (!plan.count) { return 0; }
  if (plan.change.length) {
    recordUndo();
    plan.change.forEach(function (id) {
      const o = findObj(id) as ImageObject;
      o.part = sanitizePart(partWith(o.part, { label: label, src: 'user' }))!;
    });
    markDirty();
    refreshPartBadges();
    emitCore('labels', { ids: plan.change.slice(), by: 'user' });
    memoryLabelsChanged();
  }
  toast(plan.text + (plan.change.length ? ' (되돌리기 Ctrl+Z)' : ''), undefined);
  showPartLearnTip();
  return plan.count;
}

/* 숫자키를 글자 치기 · 전체 선택과 가른다. 시트 이름 칸이 열린 줄 알고 Ctrl+A 뒤에 숫자가 든 이름을 치면, 모든 그림의
   종류가 잇달아 바뀌고 사람이 확인한 것으로 굳어 버린다. */
const PART_TYPING_MS = 800;
let partTypedAt = 0; // 마지막으로 글자나 띄어쓰기를 친 때. 숫자는 세지 않고, 화면을 누르면 0
let partAllSig = ''; // Ctrl+A 로 모두 고른 것들의 id. 화면을 누르면 ''
let partAllWarned = '';

function partSelectionSig(): string { return wiz.selectedIds.slice().sort().join('|'); }

/** 글자 · 띄어쓰기 · 한글을 친 때를 적는다. Ctrl 따위를 함께 누른 것과 숫자는 세지 않는다. */
function notePartTyping(e: KeyboardEvent): void {
  if (e.ctrlKey || e.metaKey || e.altKey) { return; }
  const k = e.key || '';
  if ((k.length === 1 && !/^(Digit|Numpad)[0-9]$/.test(e.code || '')) || k === 'Process' || e.keyCode === 229) {
    partTypedAt = Date.now();
  }
}

/** Ctrl+A 로 모두 골랐다고 적어 둔다. 그대로면 숫자키로 한꺼번에 바꾸지 않는다. */
export function markPartSelectAll(): void { partAllSig = partSelectionSig(); partAllWarned = ''; }

/** 글자를 치는 중인가. 0.8초 안에 글자를 쳤고 그 뒤에 누른 곳이 없으면 참이다. 그때는 숫자키와 Enter 를 종류로 받지 않는다. */
export function partTyping(): boolean { return !!partTypedAt && Date.now() - partTypedAt < PART_TYPING_MS; }

/** 숫자키를 종류로 받지 않을 때 참이다. 글자를 치는 중이거나(섞인 숫자도 글자로 본다), Ctrl+A 로 모두 고른 그대로일 때다.
    모두 고른 그대로면 바꿀 그림을 직접 고르라고 한 번만 알린다. */
export function partDigitBlocked(e: KeyboardEvent): boolean {
  if (partTyping()) { partTypedAt = Date.now(); return true; }
  if (wiz.selectedIds.length < 2 || !partAllSig || partAllSig !== partSelectionSig()) { return false; }
  e.preventDefault();
  if (partAllWarned !== partAllSig) {
    partAllWarned = partAllSig;
    toast('전체 선택(Ctrl+A)으로는 종류를 한꺼번에 바꾸지 않아요 — 바꿀 그림만 골라 주세요 (Shift+클릭·끌어서 고르기)', undefined);
  }
  return true;
}

/** AI 짐작이 맞다고 사람이 굳힌다. 확인한 이름표는 다음 AI 학습 자료가 된다. */
export function confirmPartLabel(id: string): void {
  const o = findObj(id);
  if (!canSave || !o || o.type !== 'image') { return; }
  const p = o.part;
  if (!p || p.label === PART_LABELS[PART_LABELS.length - 1]) { toast('종류를 숫자키 1~9로 골라 주세요', undefined); return; }
  if (p.src === 'user') { toast('이미 확인한 종류예요 — 바꾸려면 숫자키 1~9', undefined); return; }
  recordUndo();
  o.part = sanitizePart(partWith(p, { src: 'user' }))!;
  markDirty();
  syncImageToolbar(o);
  refreshPartBadges();
  toast('확인했어요 — 다음 학습에 씁니다', undefined);
}
