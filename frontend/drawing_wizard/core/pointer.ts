// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 그림 판을 눌렀을 때 할 일 가르기. */
import { els } from './els';
import { currentSheet } from './history';
import { canSave } from './load';
import { cancelEyedrop, eyedropArmed } from './object-actions';
import { isShapeType, num } from './rules';
import { startMarqueeSelect } from './selection';
import { startDrawShape } from './shape-draw';
import { konvaStage, pointerLogical } from './stage';
import { commitActiveEdit, createTextAt, editingTextarea, textJustOpenedUntil } from './text-edit';
import { annoMode, setAnnoMode } from './tool-mode';

let lastDownTs = -1000; // stage mousedown 이중발화 dedupe: 직전 처리 down의 timeStamp
let lastDownX = -9999; // 직전 처리 down의 clientX
let lastDownY = -9999; // 직전 처리 down의 clientY

export function onStageMouseDown(e) {
  if (!canSave || !currentSheet()) { return; }
  if (eyedropArmed && e.target === konvaStage) { cancelEyedrop(); return; }   // 빈 곳 클릭 = 스포이트 취소
  // 펜/지우개는 pointer 핸들러(onStagePointerDown) 전담 — mousedown 은 no-op(러버밴드·선택 이중발동 차단).
  if (annoMode === 'pen' || annoMode === 'eraser') { return; }
  /* 같은 물리 클릭의 stage 'mousedown' 이중발화 dedupe(플랫폼별 pointer/mouse
     이중 매핑 방어): 50ms·2px 내 중복 down은 같은 제스처로 보고 무시한다. */
  const devt = e.evt || {};
  const downTs = num(devt.timeStamp);
  const downX = num(devt.clientX);
  const downY = num(devt.clientY);
  if (Math.abs(downTs - lastDownTs) < 50 && Math.abs(downX - lastDownX) < 2 && Math.abs(downY - lastDownY) < 2) { return; }
  lastDownTs = downTs; lastDownX = downX; lastDownY = downY;
  if (editingTextarea) {
    if (Date.now() < textJustOpenedUntil) { return; }   // 방금 연 오버레이 보호(커밋 없이 무시, 2중 방어)
    if (commitActiveEdit) { commitActiveEdit(); }        // 편집 중 바깥 클릭 = 동기 커밋(editingTextarea=null)
    if (annoMode === 'select') { return; }  // select 모드면 커밋만(같은 클릭으로 다음 액션 없음)
    // 텍스트/도형 모드면 아래로 계속 진행 — 같은 클릭이 다음 액션을 시작(좌표는 blur 후에도 유효)
  }
  if (annoMode === 'text') {
    /* [근본 수정] mousedown 브라우저 기본동작(비포커스 대상 클릭 → 기존 포커스 해제)이
       핸들러에서 연 textarea를 즉시 blur→빈 텍스트 삭제한다(실마우스에서만 재현,
       합성 이벤트는 기본동작 미실행). preventDefault로 포커스 이동을 차단한다. */
    if (devt.preventDefault) { devt.preventDefault(); }
    const pt = pointerLogical(devt);
    setAnnoMode('select');
    createTextAt(pt.x, pt.y);
    return;
  }
  if (isShapeType(annoMode)) {
    if (devt.preventDefault) { devt.preventDefault(); }  // 드로잉 제스처 중 네이티브 선택/드래그 기본동작 차단
    startDrawShape(e);
    return;
  }
  /* select 모드 빈 영역 */
  if (e.target !== konvaStage) { return; }   // 다중 선택 bbox(transformer overdraw)는 여기 도달 X
  if (devt.ctrlKey || devt.metaKey) {
    if (devt.preventDefault) { devt.preventDefault(); }  // Ctrl+클릭 텍스트 생성도 동일 보호
    const cp = pointerLogical(devt);
    createTextAt(cp.x, cp.y);
    return;
  }
  // 빈 영역: 드래그=러버밴드 다중 선택 / 순수 클릭=선택 해제 + 폼 투과(이동 임계 4px로 판별).
  startMarqueeSelect(e);
}

export function onStageDblClick(e) {
  if (!canSave || annoMode !== 'select' || !currentSheet()) { return; }
  if (e.target !== konvaStage) { return; }
  const evt = e.evt;
  els.anno.style.pointerEvents = 'none';
  const under = document.elementFromPoint(evt.clientX, evt.clientY);
  els.anno.style.pointerEvents = '';
  if (under && els.form.contains(under)) {
    const cell = under.closest('[data-dws-form-key]');
    if (cell) { cell.focus(); }
  }
  /* 빈 영역 더블클릭은 무동작 — 텍스트 생성 경로는 [텍스트] 버튼 + Ctrl+클릭으로 통일 */
}
