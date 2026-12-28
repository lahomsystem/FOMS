/** 시트마다 따로 두는 되돌리기. */
import { markDirty } from './backup';
import { renderForm } from './form';
import { memoryLabelsChanged } from './part-memory';
import { partSplitHint, partSplitUndone } from './part-split';
import { deselect, rebuildAnno } from './selection';
import { wiz } from './state';
import type { Sheet, SheetHistory, SheetObject, UndoStep } from './types';

export let undoStack: UndoStep[] = [];
export let redoStack: UndoStep[] = [];
export let sheetHistories: Record<string, SheetHistory> = {}; // 시트 id 마다 따로 두어, 시트를 오가도 되돌릴 수 있다

export function currentSheet(): Sheet | undefined { return wiz.state.sheets[wiz.current]; }

export function cloneSheet(s: Sheet): Sheet { return JSON.parse(JSON.stringify(s)); }

export function findObj(id: string | null | undefined): SheetObject | null {
  const cs = currentSheet();
  if (!cs) { return null; }
  const objs = cs.objects || [];
  return objs.find(function (o) { return o.id === id; }) || null;
}

/** 지금 시트의 되돌리기와 다시 하기를 undoStack · redoStack 에 잇는다. 없으면 새로 만든다. */
export function bindSheetHistory(): void {
  const cs = currentSheet();
  if (!cs || !cs.id) { undoStack = []; redoStack = []; return; }
  let h = sheetHistories[cs.id];
  if (!h) { h = sheetHistories[cs.id] = { undo: [], redo: [] }; }
  undoStack = h.undo;
  redoStack = h.redo;
}

/** 서버에서 다시 불러왔을 때 모든 시트의 되돌리기를 버리고 새로 시작한다. */
export function resetAllHistories(): void {
  sheetHistories = {};
  bindSheetHistory();
}

export function pushUndoSnapshot(snap: UndoStep): void {
  undoStack.push(snap);
  if (undoStack.length > 50) { undoStack.shift(); }
  redoStack.length = 0;
}

/** 고치기 바로 앞에 부른다. 시트가 없을 때는 부르지 않는다. */
export function recordUndo(): void { pushUndoSnapshot(cloneSheet(currentSheet()!)); }

/** 되돌리기 이력에서 꺼낸 시트로 바꾼다. 자재표 계산 칸 입력(calc)과 시공 체크리스트(checklist)는 그림 편집 이력이 아니라
    지금 값을 그대로 이어 쓴다(되돌리기가 계산 칸에 친 숫자나 적어 둔 글을 지우지 않게). */
function swapInHistory(next: UndoStep): void {
  const { calc, checklist } = currentSheet()!;
  if (calc) { next.calc = calc; } else { delete next.calc; }
  if (checklist) { next.checklist = checklist; } else { delete next.checklist; }
  wiz.state.sheets[wiz.current] = next;
}

export function undo(): void {
  if (!undoStack.length) { partSplitHint(false); return; }   // 나누기로 생긴 시트면 어디서 되돌리는지 알린다
  redoStack.push(cloneSheet(currentSheet()!));
  swapInHistory(undoStack.pop()!);
  partSplitUndone();   // 자동 배치 '시트 나누기'를 되돌렸으면 새 시트로 옮긴 그림도 거둔다(두 시트에 겹치지 않게)
  deselect();
  renderForm();
  rebuildAnno();
  markDirty();
  memoryLabelsChanged();   // 되돌린 이름표도 기억에 맞춘다
}

export function redo(): void {
  if (!redoStack.length) { partSplitHint(true); return; }   // 나누기를 막 되돌린 시트면 다시 나누는 길을 알린다
  undoStack.push(cloneSheet(currentSheet()!));
  swapInHistory(redoStack.pop()!);
  deselect();
  renderForm();
  rebuildAnno();
  markDirty();
  memoryLabelsChanged();
}
