// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 시트마다 따로 두는 되돌리기. */
import { markDirty } from './backup';
import { renderForm } from './form';
import { memoryLabelsChanged } from './part-memory';
import { partSplitHint, partSplitUndone } from './part-split';
import { deselect, rebuildAnno } from './selection';
import { wiz } from './state';

export let undoStack = [];
export let redoStack = [];
export let sheetHistories = {}; // 시트 id → {undo:[], redo:[]} — 시트를 오가도 실행 취소 이력 유지

export function currentSheet() { return wiz.state.sheets[wiz.current]; }

export function cloneSheet(s) { return JSON.parse(JSON.stringify(s)); }

export function findObj(id) {
  const cs = currentSheet();
  if (!cs) { return null; }
  const objs = cs.objects || [];
  for (let i = 0; i < objs.length; i++) { if (objs[i].id === id) { return objs[i]; } }
  return null;
}

/** 현재 시트의 실행 취소/다시 실행 스택을 undoStack/redoStack 에 연결한다(없으면 새로 만든다). */
export function bindSheetHistory() {
  const cs = currentSheet();
  if (!cs || !cs.id) { undoStack = []; redoStack = []; return; }
  let h = sheetHistories[cs.id];
  if (!h) { h = sheetHistories[cs.id] = { undo: [], redo: [] }; }
  undoStack = h.undo;
  redoStack = h.redo;
}

/** 전체 이력 초기화(서버 상태 재로드) — 모든 시트 스택을 버리고 현재 시트에 새로 연결한다. */
export function resetAllHistories() {
  sheetHistories = {};
  bindSheetHistory();
}

export function pushUndoSnapshot(snap) {
  undoStack.push(snap);
  if (undoStack.length > 50) { undoStack.shift(); }
  redoStack.length = 0;
}

export function recordUndo() { pushUndoSnapshot(cloneSheet(currentSheet())); }

/** 되돌리기 이력에서 꺼낸 시트로 바꾼다. 자재표 계산 칸 입력(calc)은 그림 편집 이력이 아니라
    지금 값을 그대로 이어 쓴다(되돌리기가 계산 칸에 친 숫자를 지우지 않게). */
function swapInHistory(next) {
  const calc = currentSheet().calc;
  if (calc) { next.calc = calc; } else { delete next.calc; }
  wiz.state.sheets[wiz.current] = next;
}

export function undo() {
  if (!undoStack.length) { partSplitHint(false); return; }   // 나누기로 생긴 시트면 어디서 되돌리는지 알린다
  redoStack.push(cloneSheet(currentSheet()));
  swapInHistory(undoStack.pop());
  partSplitUndone();   // 자동 배치 '시트 나누기'를 되돌렸으면 새 시트로 옮긴 그림도 거둔다(두 시트에 겹치지 않게)
  deselect();
  renderForm();
  rebuildAnno();
  markDirty();
  memoryLabelsChanged();   // 되돌린 이름표도 기억에 맞춘다
}

export function redo() {
  if (!redoStack.length) { partSplitHint(true); return; }   // 나누기를 막 되돌린 시트면 다시 나누는 길을 알린다
  undoStack.push(cloneSheet(currentSheet()));
  swapInHistory(redoStack.pop());
  deselect();
  renderForm();
  rebuildAnno();
  markDirty();
  memoryLabelsChanged();
}
