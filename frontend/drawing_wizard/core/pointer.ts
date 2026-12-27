/** 그림 판을 눌렀을 때 할 일 가르기. */
import { els } from './els';
import { currentSheet } from './history';
import { canSave } from './load';
import { cancelEyedrop, eyedropArmed } from './object-actions';
import { isShapeType } from './rules';
import { startMarqueeSelect } from './selection';
import { startDrawShape } from './shape-draw';
import { konvaStage, pointerLogical } from './stage';
import { commitActiveEdit, createTextAt, editingTextarea, textJustOpenedUntil } from './text-edit';
import { annoMode, setAnnoMode } from './tool-mode';

/* 바로 앞에 누른 때와 자리. 처음 누른 것이 걸리지 않게 멀리 둔다. */
let lastDownTs = -1000;
let lastDownX = -9999;
let lastDownY = -9999;

/** 한 번 눌렀는데 그림 판이 두 번 알린 것인지. 기기에 따라 pointer 와 mouse 로 따로 온다. */
function isSamePress(evt: MouseEvent): boolean {
  if (Math.abs(evt.timeStamp - lastDownTs) < 50 && Math.abs(evt.clientX - lastDownX) < 2 && Math.abs(evt.clientY - lastDownY) < 2) { return true; }
  lastDownTs = evt.timeStamp; lastDownX = evt.clientX; lastDownY = evt.clientY;
  return false;
}

/** 고치던 글을 마친다. 누른 일이 거기서 끝나면 참이고, 글이나 도형을 넣는 중이었으면 거짓이라 그대로 이어서 넣는다. */
function endsWithEdit(): boolean {
  if (!editingTextarea) { return false; }
  if (Date.now() < textJustOpenedUntil) { return true; }   // 방금 연 칸은 닫지 않는다
  if (commitActiveEdit) { commitActiveEdit(); }
  return annoMode === 'select';
}

export function onStageMouseDown(e: Konva.KonvaEvent): void {
  if (!canSave || !currentSheet()) { return; }
  if (eyedropArmed && e.target === konvaStage) { cancelEyedrop(); return; }
  if (annoMode === 'pen' || annoMode === 'eraser') { return; }   // 펜과 지우개는 onStagePointerDown 이 맡는다
  const press = e as Konva.KonvaEvent<MouseEvent>;
  if (!isSamePress(press.evt) && !endsWithEdit()) { pressWithTool(press); }
}

function pressWithTool(press: Konva.KonvaEvent<MouseEvent>): void {
  if (annoMode === 'text') { addTextAt(press.evt); return; }
  if (isShapeType(annoMode)) {
    press.evt.preventDefault();   // 그리는 동안 글이 골라지지 않게 한다
    startDrawShape(press.evt, annoMode);
    return;
  }
  if (press.target === konvaStage) { pressEmpty(press); }
}

/** 누른 자리에 글 칸을 연다. 브라우저가 누른 데로 초점을 옮기면 칸이 열리자마자 닫히므로 그것부터 막는다. */
function addTextAt(evt: MouseEvent): void {
  evt.preventDefault();
  const pt = pointerLogical(evt);
  setAnnoMode('select');
  createTextAt(pt.x, pt.y);
}

/** 고르기에서 빈 데를 눌렀다. Ctrl · Cmd 를 누른 채면 글을 넣고, 아니면 끌어서 여럿을 고른다. */
function pressEmpty(press: Konva.KonvaEvent<MouseEvent>): void {
  const evt = press.evt;
  if (evt.ctrlKey || evt.metaKey) {
    evt.preventDefault();
    const pt = pointerLogical(evt);
    createTextAt(pt.x, pt.y);
    return;
  }
  startMarqueeSelect(press);
}

/** 빈 데를 두 번 누르면 그 밑의 양식 칸을 고치게 한다. */
export function onStageDblClick(e: Konva.KonvaEvent): void {
  if (!canSave || annoMode !== 'select' || !currentSheet()) { return; }
  if (e.target !== konvaStage) { return; }
  const evt = e.evt as MouseEvent;
  els.anno.style.pointerEvents = 'none';
  const under = document.elementFromPoint(evt.clientX, evt.clientY);
  els.anno.style.pointerEvents = '';
  if (under && els.form.contains(under)) {
    const cell = under.closest<HTMLElement>('[data-dws-form-key]');
    if (cell) { cell.focus(); }
  }
}
