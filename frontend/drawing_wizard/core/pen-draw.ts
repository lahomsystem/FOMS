// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 펜으로 그리고 지우개로 지우기. */
import { markDirty } from './backup';
import { HI_OPACITY, PEN_MAX_COORDS, PEN_MIN_STEP_SQ, PEN_TENSION } from './config';
import { currentSheet, recordUndo } from './history';
import { canSave } from './load';
import { buildNode } from './nodes';
import { isLockedNode, spliceObject } from './object-actions';
import { normalizePenPoints, rid } from './rules';
import { nodeById, rebuildAnno } from './selection';
import { konvaLayer, konvaStage, pointerLogical, transformer } from './stage';
import { toast } from './toast';
import { annoMode, hiColor, hiWidth, penColor, penMode, penWidth } from './tool-mode';

export let isDrawingPen = false; // 프리핸드/지우개 포인터 스트로크 진행 중(터치 팬/핀치 억제 = 팜 리젝션)
export let lastPointerType = 'mouse'; // 최근 스테이지 pointerdown 입력 종류(pen/mouse/touch) — 손가락 드래그 차단용

/* ---- 프리핸드 펜(포인터 이벤트 + 팜 리젝션) -----------------------------
   펜 모드 + pointerType 'pen'|'mouse' → 스트로크. 'touch'(손가락) → 미그리기(팜 리젝션).
   입력 종류는 모든 모드에서 추적(lastPointerType) — 손가락 드래그(객체 이동) 차단에 사용. */
export function onStagePointerDown(e) {
  const devt = e.evt || {};
  lastPointerType = devt.pointerType || 'mouse';
  const pt = devt.pointerType;
  if (annoMode === 'eraser') {                    // 지우개: 펜슬·마우스로 획 위를 지나며 통째 삭제
    if (!canSave || !currentSheet()) { return; }
    if (pt && pt !== 'pen' && pt !== 'mouse') { return; }   // 손가락(touch) → 안 지움(네비/팜 리젝션)
    if (isDrawingPen) { return; }                 // 이미 포인터 스트로크 진행 중(멀티포인터 방어)
    startEraseStroke(devt);
    return;
  }
  if (annoMode !== 'pen') { return; }            // 펜 모드에서만 pointer 그리기 활성(select/도형은 mouse 경로)
  if (!canSave || !currentSheet()) { return; }
  if (pt && pt !== 'pen' && pt !== 'mouse') { return; }   // 손가락(touch) → 안 그림
  if (isDrawingPen) { return; }                  // 이미 스트로크 진행 중(멀티포인터 방어)
  startPenStroke(devt);
}

/** 시트에 pen 객체 1건 push(가변 points). 200개 캡 도달 시 skip(저장 400 예방).
    penMode='hi'(형광펜)면 형광 색·굵기 + 반투명(opacity) 필드를 부여한다. */
function commitPenObject(points) {
  const cs = currentSheet();
  if (!cs) { return null; }
  const pts = normalizePenPoints(points);
  if (pts.length < 4) { return null; }
  if ((cs.objects || []).length >= 200) { toast('한 시트의 객체가 200개를 넘어 더 그릴 수 없습니다.'); return null; }
  const hi = (penMode === 'hi');
  const o = {
    id: rid('o-'), type: 'pen', points: pts,
    stroke: hi ? hiColor : penColor, strokeWidth: hi ? hiWidth : penWidth, rotation: 0
  };
  if (hi) { o.opacity = HI_OPACITY; }
  cs.objects.push(o);
  return o;
}

/** 프리핸드 스트로크 시작 — 라이브 프리뷰 draft + window pointer 리스너로 점 누적/커밋. */
function startPenStroke(devt) {
  if (devt.preventDefault) { devt.preventDefault(); }   // 브라우저 기본(스크롤·선택) 억제
  const p = pointerLogical(devt);
  let pts = [p.x, p.y];
  let lastPt = p;
  const pointerId = devt.pointerId;
  let recorded = false;   // undo 는 실제 점 추가 시 1회만(단순 탭은 스택 오염 방지)
  let committed = false;
  const hi = (penMode === 'hi');   // 형광펜: 반투명 굵은 획(라이브 프리뷰도 동일하게 반영)
  const draft = new Konva.Line({
    points: pts.slice(), stroke: hi ? hiColor : penColor, strokeWidth: hi ? hiWidth : penWidth,
    tension: PEN_TENSION, lineCap: 'round', lineJoin: 'round', name: 'anno-draft', listening: false
  });
  if (hi) { draft.opacity(HI_OPACITY); draft.globalCompositeOperation('multiply'); }
  konvaLayer.add(draft);
  transformer.moveToTop();
  isDrawingPen = true;

  function samePointer(nativeEvt) {
    return pointerId == null || nativeEvt.pointerId == null || nativeEvt.pointerId === pointerId;
  }
  function move(nativeEvt) {
    if (!samePointer(nativeEvt)) { return; }   // 다른 포인터(팜 등) 무시
    if (nativeEvt.preventDefault) { nativeEvt.preventDefault(); }
    const q = pointerLogical(nativeEvt);
    const dx = q.x - lastPt.x, dy = q.y - lastPt.y;
    if (dx * dx + dy * dy < PEN_MIN_STEP_SQ) { return; }   // 점 단순화(2px 미만 skip)
    if (!recorded) { recordUndo(); recorded = true; }
    pts.push(q.x, q.y);
    lastPt = q;
    draft.points(pts.slice());
    konvaLayer.batchDraw();
    if (pts.length >= PEN_MAX_COORDS) {
      // 상한 도달 → 현재까지 커밋하고 같은 지점부터 새 스트로크로 이어간다(64KB·200객체 보호).
      const mid = commitPenObject(pts);
      if (mid) {
        committed = true;
        const mn = buildNode(mid);
        if (mn) { mn.draggable(false); konvaLayer.add(mn); nodeById[mid.id] = mn; }
        transformer.moveToTop();
      }
      pts = [q.x, q.y];
      draft.points(pts.slice());
    }
  }
  function up(nativeEvt) {
    if (nativeEvt.type !== 'pointercancel' && !samePointer(nativeEvt)) { return; }
    window.removeEventListener('pointermove', move, true);
    window.removeEventListener('pointerup', up, true);
    window.removeEventListener('pointercancel', up, true);
    isDrawingPen = false;
    draft.destroy();
    if (pts.length >= 4 && commitPenObject(pts)) { committed = true; }
    if (committed) { markDirty(); rebuildAnno(); }   // 펜 모드 유지(선택 안 함=연속 필기), draggable=false 재적용
    else { konvaLayer.batchDraw(); }
  }
  window.addEventListener('pointermove', move, true);
  window.addEventListener('pointerup', up, true);
  window.addEventListener('pointercancel', up, true);
}

/** getIntersection 결과(리치 텍스트는 Group 내부 조각) → objId 를 가진 .anno 조상 노드. */
function annoNodeFromHit(hit) {
  let n = hit;
  while (n && n !== konvaLayer) {
    if (typeof n.name === 'function' && n.name() === 'anno' && n.getAttr('objId')) { return n; }
    n = n.getParent();
  }
  return null;
}

/** 지우개 스트로크 — 포인터 아래 주석 노드를 즉시 제거(진행형)하고, 제스처 종료 시 state 정리. */
function startEraseStroke(devt) {
  if (devt.preventDefault) { devt.preventDefault(); }
  const pointerId = devt.pointerId;
  let recorded = false;   // 첫 삭제 시 1회만 undo 스냅샷(빈 제스처는 스택 오염 방지)
  let erased = false;
  isDrawingPen = true;    // 팜 리젝션 재사용: 제스처 중 손가락 네비/핀치 억제

  function eraseAt(nativeEvt) {
    const hit = konvaStage.getIntersection(pointerLogical(nativeEvt));
    if (!hit) { return; }
    const node = annoNodeFromHit(hit);
    if (!node) { return; }
    const id = node.getAttr('objId');
    if (!id || isLockedNode(node)) { return; }   // 잠긴 객체는 지우개로도 지우지 않는다
    if (!recorded) { recordUndo(); recorded = true; }   // 첫 삭제 직전 스냅샷(제스처당 1회 undo)
    spliceObject(id);
    node.destroy();
    delete nodeById[id];
    erased = true;
    konvaLayer.batchDraw();   // 아래 겹친 획이 다음 판정에서 드러나도록 즉시 반영
  }
  function samePointer(nativeEvt) {
    return pointerId == null || nativeEvt.pointerId == null || nativeEvt.pointerId === pointerId;
  }
  function move(nativeEvt) {
    if (!samePointer(nativeEvt)) { return; }
    if (nativeEvt.preventDefault) { nativeEvt.preventDefault(); }
    eraseAt(nativeEvt);
  }
  function up(nativeEvt) {
    if (nativeEvt.type !== 'pointercancel' && !samePointer(nativeEvt)) { return; }
    window.removeEventListener('pointermove', move, true);
    window.removeEventListener('pointerup', up, true);
    window.removeEventListener('pointercancel', up, true);
    isDrawingPen = false;
    if (erased) { markDirty(); rebuildAnno(); }   // 지우개 모드 유지(연속 삭제), 선택 복원 없음
    else { konvaLayer.batchDraw(); }
  }
  eraseAt(devt);   // pointerdown 지점 즉시 판정(탭으로도 삭제)
  window.addEventListener('pointermove', move, true);
  window.addEventListener('pointerup', up, true);
  window.addEventListener('pointercancel', up, true);
}
