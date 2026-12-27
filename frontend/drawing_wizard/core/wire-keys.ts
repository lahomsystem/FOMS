// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 단축키. */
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

let lastArrowUndoTs = 0;

// 키보드: 저장 / undo·redo / 삭제 / 화살표 이동 / Esc
function onKeyDown(e) {
  // 라이트박스 열림 시: ESC 로 닫고 다른 단축키는 모달 우선으로 무시.
  if (els.lightbox && !els.lightbox.hidden) {
    if (e.key === 'Escape') { e.preventDefault(); closeLightbox(); }
    return;
  }
  // 단축키 도움말 열림 시: Esc 로 닫고 다른 단축키는 무시.
  if (isHelpOpen()) {
    if (e.key === 'Escape') { e.preventDefault(); closeHelp(); }
    return;
  }
  // 모달 창이 열려 있으면 뒤 캔버스 단축키는 받지 않는다 — Ctrl+S 저장만 통과(규칙 창은 자기가 막고 안내, 실화면 QA V1).
  if (modalDialogOpen() && !((e.ctrlKey || e.metaKey) && (e.key === 's' || e.key === 'S'))) { return; }
  const ae = document.activeElement;
  const editing = !!(ae && (ae.isContentEditable || ae.tagName === 'TEXTAREA' || ae.tagName === 'INPUT' || ae.tagName === 'SELECT'));
  const meta = e.ctrlKey || e.metaKey;
  if (meta && (e.key === 's' || e.key === 'S')) { e.preventDefault(); save(); return; }
  if (editing) { return; }
  // '?'(Shift+/) = 단축키 도움말
  if (!meta && !e.altKey && (e.key === '?' || (e.shiftKey && e.code === 'Slash'))) {
    e.preventDefault(); openHelp(); return;
  }
  /* 줌 단축키: Ctrl+0 화면 폭 맞춤 · Ctrl+1 100% · Ctrl+=/Ctrl+- 확대/축소(브라우저 페이지 줌 대신). */
  if (meta && !e.altKey) {
    if (e.key === '0' || e.code === 'Digit0' || e.code === 'Numpad0') { e.preventDefault(); fitZoom(); return; }
    if (e.key === '1' || e.code === 'Digit1' || e.code === 'Numpad1') { e.preventDefault(); setZoom(1); return; }
    if (e.key === '=' || e.key === '+' || e.code === 'Equal' || e.code === 'NumpadAdd') { e.preventDefault(); zoomByStep(0.1); return; }
    if (e.key === '-' || e.key === '_' || e.code === 'Minus' || e.code === 'NumpadSubtract') { e.preventDefault(); zoomByStep(-0.1); return; }
  }
  if (e.key === 'Escape') {
    if (eyedropArmed) { cancelEyedrop(); return; }   // 스포이트 대기 중이면 취소만
    if (annoMode !== 'select') { setAnnoMode('select'); } else { deselect(); }
    return;
  }
  // Ctrl/Cmd+L = 선택 잠금 토글, Ctrl/Cmd+Shift+L·Ctrl+Alt+L = 이 시트 전체 잠금 해제(한글 자판은 code 기준)
  if (canSave && meta && (e.key === 'l' || e.key === 'L' || e.code === 'KeyL')) {
    e.preventDefault();
    if (e.shiftKey || e.altKey) { unlockAllOnSheet(); } else { toggleLockSelected(); }
    return;
  }
  /* 'T' 단축키(수정자 없음, 한글 자판은 code 기준): 텍스트 모드 무장.
     Ctrl+T는 Chrome 예약 단축키라 웹페이지가 가로챌 수 없어 무수정자 T로 대체. */
  if (canSave && !meta && !e.altKey && (e.key === 't' || e.key === 'T' || e.code === 'KeyT')) {
    e.preventDefault();
    setAnnoMode('text');
    return;
  }
  if (meta && (e.key === 'z' || e.key === 'Z')) { e.preventDefault(); if (e.shiftKey) { redo(); } else { undo(); } return; }
  if (meta && (e.key === 'y' || e.key === 'Y')) { e.preventDefault(); redo(); return; }
  /* 포토샵식 단축키 A: Ctrl+A 전체 선택 · Ctrl+D 선택 해제 · Ctrl+J 제자리 복제 ·
     Ctrl+]/[ 한 층 앞/뒤 · Ctrl+Shift+]/[ 맨 앞/맨 뒤. 한글 자판은 code 기준으로 함께 본다.
     Ctrl+D(북마크)·Ctrl+J(다운로드) 브라우저 기본 동작은 막는다. */
  if (meta && !e.altKey && (e.key === 'a' || e.key === 'A' || e.code === 'KeyA')) {
    e.preventDefault(); selectAllOnSheet(); return;
  }
  if (meta && !e.altKey && (e.key === 'd' || e.key === 'D' || e.code === 'KeyD')) {
    e.preventDefault(); deselect(); return;
  }
  if (meta && !e.altKey && (e.key === 'j' || e.key === 'J' || e.code === 'KeyJ')) {
    e.preventDefault(); if (canSave) { duplicateSelectedInPlace(); } return;
  }
  if (meta && !e.altKey && (e.code === 'BracketRight' || e.code === 'BracketLeft' || e.key === ']' || e.key === '[' || e.key === '}' || e.key === '{')) {
    e.preventDefault();
    if (!canSave) { return; }
    const fwd = (e.code === 'BracketRight' || e.key === ']' || e.key === '}');
    reorderSelected(fwd ? (e.shiftKey ? 'front' : 'up') : (e.shiftKey ? 'back' : 'down'));
    return;
  }
  /* 그림 종류 단축키(수정자 없음): 1~9 = 종류 목록 순서, 0 = 미분류.
     여러 장을 골랐으면 고른 그림 전부에 같은 종류(되돌리기 한 번, 글자·도형은 건너뜀).
     글자를 치다 섞인 숫자와 Ctrl+A 전체 선택 그대로의 숫자는 받지 않는다(partDigitBlocked — 사용성 재평가 QA3). */
  if (canSave && !meta && !e.altKey && wiz.selected && /^(Digit|Numpad)[0-9]$/.test(e.code)) {
    const digit = parseInt(e.code.slice(-1), 10);
    const digitLabel = PART_LABELS[digit === 0 ? PART_LABELS.length - 1 : digit - 1];
    const partObj = findObj(wiz.selected);
    if (partDigitBlocked(e)) { return; }
    if (wiz.selectedIds.length <= 1 && partObj && partObj.type === 'image') {
      e.preventDefault();
      setPartLabel(partObj.id, digitLabel);
      return;
    }
    if (wiz.selectedIds.length > 1 && !e.repeat && setPartLabelMany(wiz.selectedIds.slice(), digitLabel)) { e.preventDefault(); return; }
  }
  /* Enter(그림 하나를 골랐을 때) = AI 짐작이 맞음 → 사람 확인으로 굳힌다(다음 AI 학습 자료).
     글자 편집 중(위 editing)·단추나 링크에 초점이 있으면 원래 Enter 동작 그대로, 한글 조합 중·꾹 누름 반복은 건드리지 않는다. */
  if (canSave && e.key === 'Enter' && !e.repeat && !meta && !e.altKey && !e.shiftKey && !e.isComposing && e.keyCode !== 229 &&
      wiz.selected && wiz.selectedIds.length === 1 && !(ae && ae !== document.body && /^(BUTTON|A|SUMMARY)$/.test(ae.tagName)) &&
      !partTyping()) {   // 글자를 치다 누른 Enter 는 '맞음'이 아니다(재평가 QA3)
    const okObj = findObj(wiz.selected);
    if (okObj && okObj.type === 'image') { e.preventDefault(); confirmPartLabel(okObj.id); return; }
  }
  /* 도구 단축키(수정자 없음): V 선택 · U 도형 · P 펜 · E 지우개 · I 이미지 추가.
     버튼과 같은 동작이 되도록 버튼 click 을 그대로 부른다. */
  if (canSave && !meta && !e.altKey) {
    let toolBtnId = null;
    if (e.key === 'v' || e.key === 'V' || e.code === 'KeyV') { toolBtnId = 'dws-btn-select'; }
    else if (e.key === 'u' || e.key === 'U' || e.code === 'KeyU') { toolBtnId = 'dws-btn-shape'; }
    else if (e.key === 'p' || e.key === 'P' || e.code === 'KeyP') { toolBtnId = 'dws-btn-pen'; }
    else if (e.key === 'e' || e.key === 'E' || e.code === 'KeyE') { toolBtnId = 'dws-btn-eraser'; }
    else if (e.key === 'i' || e.key === 'I' || e.code === 'KeyI') { toolBtnId = 'dws-file-input'; }
    if (toolBtnId) {
      const toolBtn = document.getElementById(toolBtnId);
      if (toolBtn && !toolBtn.disabled) { e.preventDefault(); toolBtn.click(); }
      return;
    }
  }
  if (!wiz.selectedIds.length) { return; }
  if (e.key === 'Delete' || e.key === 'Backspace') { e.preventDefault(); deleteSelected(); return; }
  let step = e.shiftKey ? 10 : 1, dx = 0, dy = 0;
  if (e.key === 'ArrowLeft') { dx = -step; }
  else if (e.key === 'ArrowRight') { dx = step; }
  else if (e.key === 'ArrowUp') { dy = -step; }
  else if (e.key === 'ArrowDown') { dy = step; }
  else { return; }
  e.preventDefault();
  const now = Date.now();
  if (now - lastArrowUndoTs > 500) { recordUndo(); }
  lastArrowUndoTs = now;
  // 단일·다중 공용: 선택 전체를 같은 델타로 이동.
  wiz.selectedIds.forEach(function (id) { const o = findObj(id); if (o && !o.locked) { moveObjectBy(o, dx, dy); } });
  markDirty();
  if (isMultiSelect() && transformer) { transformer.forceUpdate(); }
  positionMiniToolbar();
  positionAlignToolbar();
}
