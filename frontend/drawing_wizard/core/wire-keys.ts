/** 단축키. 앞의 것이 받으면 뒤는 보지 않으므로, 묻는 차례를 바꾸면 안 된다. */
import { moveObjectBy, positionAlignToolbar } from './align';
import { markDirty } from './backup';
import { els } from './els';
import { findObj, recordUndo, redo, undo } from './history';
import { canSave } from './load';
import { closeHelp, closeLightbox, fitZoom, isHelpOpen, modalDialogOpen, openHelp, setZoom, zoomByStep } from './menus';
import { positionMiniToolbar } from './mini-toolbar';
import {
  cancelEyedrop,
  deleteSelected,
  duplicateSelectedInPlace,
  eyedropArmed,
  reorderSelected,
  toggleLockSelected,
  unlockAllOnSheet,
} from './object-actions';
import { confirmPartLabel, partDigitBlocked, partTyping, setPartLabel, setPartLabelMany } from './part-pick';
import { save } from './save';
import { PART_LABELS } from './saved-shape';
import { deselect, isMultiSelect, selectAllOnSheet } from './selection';
import { transformer } from './stage';
import { wiz } from './state';
import { annoMode, setAnnoMode } from './tool-mode';
import type { PartLabel } from './types';

/** 글쇠를 받았으면 참이다. 참이면 나머지는 묻지 않는다. */
type TakeKey = (e: KeyboardEvent) => boolean;

const hasMeta = (e: KeyboardEvent): boolean => e.ctrlKey || e.metaKey;

/** 누른 글자. 한글 자판에서는 글자가 달라지므로 `Key…` 자리도 함께 본다. */
function isLetter(e: KeyboardEvent, letter: string): boolean {
  return e.key === letter || e.key === letter.toUpperCase() || e.code === 'Key' + letter.toUpperCase();
}

/** 저장(S)과 되돌리기(Z · Y)는 자리를 보지 않고 글자만 본다. */
function isTyped(e: KeyboardEvent, letter: string): boolean { return e.key === letter || e.key === letter.toUpperCase(); }

/** 글을 적는 칸에 커서가 있는지. */
export function isTypingIn(ae: Element | null): boolean {
  return !!ae && ((ae as HTMLElement).isContentEditable || ['TEXTAREA', 'INPUT', 'SELECT'].includes(ae.tagName));
}

/** 크게 보기나 도움말이 떠 있으면 Esc 로 닫기만 하고 다른 글쇠는 버린다. */
function overlayKey(e: KeyboardEvent): boolean {
  const isPhotoOpen = !!els.lightbox && !els.lightbox.hidden;
  if (!isPhotoOpen && !isHelpOpen()) { return false; }
  if (e.key === 'Escape') {
    e.preventDefault();
    if (isPhotoOpen) { closeLightbox(); } else { closeHelp(); }
  }
  return true;
}

/** Ctrl+S 는 창이 떠 있거나 글을 적는 중에도 받는다. 나머지는 그럴 때 도면에 닿지 않는다. */
function saveKey(e: KeyboardEvent): boolean {
  const isSave = hasMeta(e) && isTyped(e, 's');
  if (modalDialogOpen() && !isSave) { return true; }
  if (isSave) { e.preventDefault(); void save(); return true; }
  return isTypingIn(document.activeElement);
}

function helpKey(e: KeyboardEvent): boolean {
  if (hasMeta(e) || e.altKey || !(e.key === '?' || (e.shiftKey && e.code === 'Slash'))) { return false; }
  e.preventDefault();
  openHelp();
  return true;
}

/** 브라우저의 페이지 배율 대신 도면의 배율을 바꾼다. */
const ZOOM_KEYS: { names: string[]; run(): void }[] = [
  { names: ['0', 'Digit0', 'Numpad0'], run: function () { fitZoom(); } },
  { names: ['1', 'Digit1', 'Numpad1'], run: function () { setZoom(1); } },
  { names: ['=', '+', 'Equal', 'NumpadAdd'], run: function () { zoomByStep(0.1); } },
  { names: ['-', '_', 'Minus', 'NumpadSubtract'], run: function () { zoomByStep(-0.1); } },
];

function zoomKey(e: KeyboardEvent): boolean {
  if (!hasMeta(e) || e.altKey) { return false; }
  const hit = ZOOM_KEYS.find(function (one) { return one.names.includes(e.key) || one.names.includes(e.code); });
  if (!hit) { return false; }
  e.preventDefault();
  hit.run();
  return true;
}

/** Esc 는 한 번에 하나씩 물린다: 스포이트 → 그리기 도구 → 고른 것. */
function escapeKey(e: KeyboardEvent): boolean {
  if (e.key !== 'Escape') { return false; }
  if (eyedropArmed) { cancelEyedrop(); }
  else if (annoMode !== 'select') { setAnnoMode('select'); }
  else { deselect(); }
  return true;
}

/** Ctrl+L 은 고른 것을 잠그거나 풀고, Shift 나 Alt 를 함께 누르면 시트의 잠금을 모두 푼다. */
function lockKey(e: KeyboardEvent): boolean {
  if (!canSave || !hasMeta(e) || !isLetter(e, 'l')) { return false; }
  e.preventDefault();
  if (e.shiftKey || e.altKey) { unlockAllOnSheet(); } else { toggleLockSelected(); }
  return true;
}

/** 글 넣기는 T 하나로 켠다. Ctrl+T 는 브라우저가 새 탭을 여느라 내주지 않는다. */
function textKey(e: KeyboardEvent): boolean {
  if (!canSave || hasMeta(e) || e.altKey || !isLetter(e, 't')) { return false; }
  e.preventDefault();
  setAnnoMode('text');
  return true;
}

function historyKey(e: KeyboardEvent): boolean {
  const isUndo = isTyped(e, 'z');
  if (!hasMeta(e) || !(isUndo || isTyped(e, 'y'))) { return false; }
  e.preventDefault();
  if (isUndo && !e.shiftKey) { undo(); } else { redo(); }
  return true;
}

/** Ctrl 과 함께 누르는 고르기 · 복제. 브라우저의 즐겨찾기(D)와 내려받기(J)는 뜨지 않게 막는다. */
function selectionKey(e: KeyboardEvent): boolean {
  if (!hasMeta(e) || e.altKey) { return false; }
  let run: (() => void) | null = null;
  if (isLetter(e, 'a')) { run = selectAllOnSheet; }
  else if (isLetter(e, 'd')) { run = deselect; }
  else if (isLetter(e, 'j')) { run = canSave ? duplicateSelectedInPlace : function () { /* 볼 수만 있는 사람 */ }; }
  if (!run) { return false; }
  e.preventDefault();
  run();
  return true;
}

/** 대괄호가 가리키는 쪽. 자판에 따라 글자가 달라지므로 자리도 함께 본다. */
function layerWay(e: KeyboardEvent): 'front' | 'back' | null {
  if (e.code === 'BracketRight' || [']', '}'].includes(e.key)) { return 'front'; }
  return e.code === 'BracketLeft' || ['[', '{'].includes(e.key) ? 'back' : null;
}

/** Ctrl+] · [ 는 한 층 앞 · 뒤, Shift 를 함께 누르면 맨 앞 · 맨 뒤. */
function layerKey(e: KeyboardEvent): boolean {
  const way = layerWay(e);
  if (!hasMeta(e) || e.altKey || !way) { return false; }
  e.preventDefault();
  if (!canSave) { return true; }
  const oneStep = way === 'front' ? 'up' : 'down';
  reorderSelected(e.shiftKey ? way : oneStep);
  return true;
}

/** 숫자 글쇠가 가리키는 종류. 다른 글쇠와 함께 눌렀거나 숫자가 아니면 null 이다. */
function labelOf(e: KeyboardEvent): PartLabel | null {
  if (hasMeta(e) || e.altKey || !/^(Digit|Numpad)[0-9]$/.test(e.code)) { return null; }
  const digit = parseInt(e.code.slice(-1), 10);
  return PART_LABELS[digit === 0 ? PART_LABELS.length - 1 : digit - 1]!;
}

/** 고른 그림의 종류를 숫자로 정한다. 1~9 는 종류 목록의 차례, 0 은 미분류다. 여러 장이면 모두 같은 종류가 된다.
    글을 치다 섞인 숫자와 모두 고르기 바로 뒤의 숫자는 `partDigitBlocked` 가 막는다. */
function partKey(e: KeyboardEvent): boolean {
  const label = labelOf(e);
  if (!canSave || !wiz.selected || !label) { return false; }
  const picked = findObj(wiz.selected);
  if (partDigitBlocked(e)) { return true; }
  if (wiz.selectedIds.length <= 1) {
    if (!picked || picked.type !== 'image') { return false; }
    e.preventDefault();
    setPartLabel(picked.id, label);
    return true;
  }
  if (e.repeat || !setPartLabelMany(wiz.selectedIds.slice(), label)) { return false; }
  e.preventDefault();
  return true;
}

/** 다른 글쇠 없이 Enter 만 새로 눌렀는지. 한글을 짜 맞추는 중의 Enter(229)와 꾹 누른 것은 아니다. */
function isPlainEnter(e: KeyboardEvent): boolean {
  return e.key === 'Enter' && !e.repeat && !hasMeta(e) && !e.altKey && !e.shiftKey && !e.isComposing && e.keyCode !== 229;
}

/** Enter 를 누르면 눌리는 단추나 링크에 초점이 있는지. */
function isOnButton(): boolean { return /^(BUTTON|A|SUMMARY)$/.test(document.activeElement?.tagName ?? ''); }

/** 그림 하나를 골랐을 때의 Enter 는 AI 짐작이 맞다는 뜻이라 사람이 정한 것으로 굳힌다. 단추에 초점이 있거나 글을 치던 중이면 받지 않는다. */
function confirmKey(e: KeyboardEvent): boolean {
  if (!canSave || !isPlainEnter(e) || !wiz.selected || wiz.selectedIds.length !== 1) { return false; }
  if (isOnButton() || partTyping()) { return false; }
  const o = findObj(wiz.selected);
  if (!o || o.type !== 'image') { return false; }
  e.preventDefault();
  confirmPartLabel(o.id);
  return true;
}

const TOOL_BUTTONS: [letter: string, button: string][] = [
  ['v', 'dws-btn-select'], ['u', 'dws-btn-shape'], ['p', 'dws-btn-pen'], ['e', 'dws-btn-eraser'], ['i', 'dws-file-input'],
];

/** 도구 글쇠는 그 단추를 대신 누른다. */
function toolKey(e: KeyboardEvent): boolean {
  if (!canSave || hasMeta(e) || e.altKey) { return false; }
  const hit = TOOL_BUTTONS.find(function ([letter]) { return isLetter(e, letter); });
  if (!hit) { return false; }
  const button = document.getElementById(hit[1]) as HTMLButtonElement | HTMLInputElement | null;
  if (button && !button.disabled) { e.preventDefault(); button.click(); }
  return true;
}

function deleteKey(e: KeyboardEvent): boolean {
  if (!wiz.selectedIds.length) { return true; }   // 고른 것이 없으면 여기서 끝난다
  if (e.key !== 'Delete' && e.key !== 'Backspace') { return false; }
  e.preventDefault();
  deleteSelected();
  return true;
}

const ARROWS: Record<string, [dx: number, dy: number] | undefined> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
let lastArrowUndoTs = 0; // 화살표를 잇달아 누르면 되돌리기는 한 번만 남긴다

/** 화살표로 고른 것을 모두 1칸(Shift 는 10칸) 옮긴다. 잠긴 것은 그대로 둔다. */
function arrowKey(e: KeyboardEvent): boolean {
  const way = ARROWS[e.key];
  if (!way) { return false; }
  const step = e.shiftKey ? 10 : 1;
  e.preventDefault();
  const now = Date.now();
  if (now - lastArrowUndoTs > 500) { recordUndo(); }
  lastArrowUndoTs = now;
  wiz.selectedIds.forEach(function (id) {
    const o = findObj(id);
    if (o && !o.locked) { moveObjectBy(o, way[0] * step, way[1] * step); }
  });
  markDirty();
  if (isMultiSelect() && transformer) { transformer.forceUpdate(); }
  positionMiniToolbar();
  positionAlignToolbar();
  return true;
}

const TAKERS: TakeKey[] = [
  overlayKey, saveKey, helpKey, zoomKey, escapeKey, lockKey, textKey, historyKey, selectionKey, layerKey,
  partKey, confirmKey, toolKey, deleteKey, arrowKey,
];

export function onKeyDown(e: KeyboardEvent): void { TAKERS.some(function (take) { return take(e); }); }
