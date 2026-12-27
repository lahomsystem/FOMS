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
import type { PenObject, Stroke } from './types';

export let isDrawingPen = false; // 긋거나 지우는 중. 그동안 손가락으로 판을 옮기거나 키우지 않는다
export let lastPointerType = 'mouse'; // 마지막에 판을 누른 것(pen · mouse · touch). 손가락이면 놓인 것을 끌지 않는다

/** 긋고 지우는 것은 펜과 마우스만 한다. 손가락은 판을 옮기는 데 쓰고, 손바닥이 닿아도 그려지지 않게 한다. */
function isFinger(kind: string): boolean { return !!kind && kind !== 'pen' && kind !== 'mouse'; }

/** 판을 누르면 무엇으로 눌렀는지 적어 두고, 펜이나 지우개를 쓰는 중이면 시작한다. */
export function onStagePointerDown(e: Konva.KonvaEvent): void {
  const evt = e.evt as PointerEvent;
  lastPointerType = evt.pointerType || 'mouse';
  if (annoMode !== 'pen' && annoMode !== 'eraser') { return; }
  if (!canSave || !currentSheet()) { return; }
  if (isFinger(evt.pointerType) || isDrawingPen) { return; }
  if (annoMode === 'eraser') { startEraseStroke(evt); } else { startPenStroke(evt); }
}

/** 누른 그 펜이나 마우스가 움직이는 것을 뗄 때까지 따라간다. 판 밖으로 나가도 놓치지 않게 창에서 듣는다. */
function followPointer(from: PointerEvent, onMove: (evt: PointerEvent) => void, onEnd: () => void): void {
  const id = from.pointerId;
  function move(evt: PointerEvent): void {
    if (evt.pointerId !== id) { return; }
    evt.preventDefault();
    onMove(evt);
  }
  function up(evt: PointerEvent): void {
    if (evt.type !== 'pointercancel' && evt.pointerId !== id) { return; }
    window.removeEventListener('pointermove', move, true);
    window.removeEventListener('pointerup', up, true);
    window.removeEventListener('pointercancel', up, true);
    isDrawingPen = false;
    onEnd();
  }
  window.addEventListener('pointermove', move, true);
  window.addEventListener('pointerup', up, true);
  window.addEventListener('pointercancel', up, true);
}

/* ---- 펜 ---- */

function penStroke(): Stroke {
  return penMode === 'hi' ? { stroke: hiColor, strokeWidth: hiWidth } : { stroke: penColor, strokeWidth: penWidth };
}

/** 그은 획을 시트에 넣는다. 200개가 넘으면 서버가 저장을 받지 않으므로 넣지 않는다. */
function commitPenObject(points: number[]): PenObject | null {
  const cs = currentSheet();
  if (!cs) { return null; }
  const pts = normalizePenPoints(points);
  if (pts.length < 4) { return null; }
  if (cs.objects.length >= 200) { toast('한 시트의 객체가 200개를 넘어 더 그릴 수 없습니다.', undefined); return null; }
  const o: PenObject = { id: rid('o-'), type: 'pen', points: pts, ...penStroke(), rotation: 0 };
  if (penMode === 'hi') { o.opacity = HI_OPACITY; }
  cs.objects.push(o);
  return o;
}

/** 긋는 동안 보여 주는 획. */
function penDraft(points: number[]): Konva.Line {
  const draft = new Konva.Line({
    points: points, ...penStroke(),
    tension: PEN_TENSION, lineCap: 'round', lineJoin: 'round', name: 'anno-draft', listening: false
  });
  if (penMode === 'hi') { draft.opacity(HI_OPACITY); draft.globalCompositeOperation('multiply'); }
  return draft;
}

/** 획이 너무 길어져 지금까지 그은 것만 먼저 넣고 그린다. 넣었으면 참이다. */
function commitMidway(points: number[]): boolean {
  const o = commitPenObject(points);
  if (!o) { return false; }
  const node = buildNode(o);
  if (node) { node.draggable(false); konvaLayer!.add(node); nodeById[o.id] = node; }
  transformer!.moveToTop();
  return true;
}

function startPenStroke(evt: PointerEvent): void {
  evt.preventDefault();   // 화면이 밀리거나 글이 골라지지 않게 한다
  let last = pointerLogical(evt);
  let pts = [last.x, last.y];
  let recorded = false;   // 점이 하나라도 늘었을 때만 되돌리기를 남긴다. 톡 누르고 떼면 남길 것이 없다
  let committed = false;
  const draft = penDraft(pts.slice());
  konvaLayer!.add(draft);
  transformer!.moveToTop();
  isDrawingPen = true;

  followPointer(evt, function (at) {
    const q = pointerLogical(at);
    const dx = q.x - last.x, dy = q.y - last.y;
    if (dx * dx + dy * dy < PEN_MIN_STEP_SQ) { return; }
    if (!recorded) { recordUndo(); recorded = true; }
    pts.push(q.x, q.y);
    last = q;
    draft.points(pts.slice());
    konvaLayer!.batchDraw();
    if (pts.length < PEN_MAX_COORDS) { return; }
    if (commitMidway(pts)) { committed = true; }
    pts = [q.x, q.y];   // 같은 자리에서 새 획으로 잇는다
    draft.points(pts.slice());
  }, function () {
    draft.destroy();
    if (pts.length >= 4 && commitPenObject(pts)) { committed = true; }
    finishStroke(committed);
  });
}

/** 바뀐 것이 있으면 저장할 것으로 적고 다시 그린다. 이어서 쓰도록 도구는 그대로 둔다. */
function finishStroke(changed: boolean): void {
  if (changed) { markDirty(); rebuildAnno(); }
  else { konvaLayer!.batchDraw(); }
}

/* ---- 지우개 ---- */

/** 걸린 조각이 든, 시트의 것 하나에 해당하는 노드. 모양이 여럿인 글은 안쪽 조각이 걸린다. */
function annoNodeFromHit(hit: Konva.Node): Konva.Node | null {
  let n: Konva.Node | null = hit;
  while (n && n !== konvaLayer) {
    if (n.name() === 'anno' && n.getAttr('objId')) { return n; }
    n = n.getParent();
  }
  return null;
}

/** 지우개가 닿은 것. 잠근 것은 지우지 않는다. */
function erasableAt(evt: PointerEvent): { node: Konva.Node; id: string } | null {
  const hit = konvaStage!.getIntersection(pointerLogical(evt));
  const node = hit && annoNodeFromHit(hit);
  const id = node && node.getAttr('objId');
  return id && !isLockedNode(node) ? { node, id } : null;
}

/** 닿는 대로 바로 지운다. 되돌리기는 한 번 문지른 것에 하나만 남긴다. */
function startEraseStroke(evt: PointerEvent): void {
  evt.preventDefault();
  let erased = false;
  isDrawingPen = true;

  function eraseAt(at: PointerEvent): void {
    const found = erasableAt(at);
    if (!found) { return; }
    if (!erased) { recordUndo(); erased = true; }
    spliceObject(found.id);
    found.node.destroy();
    delete nodeById[found.id];
    konvaLayer!.batchDraw();   // 밑에 겹친 획이 다음에 걸리게 바로 그린다
  }
  eraseAt(evt);   // 톡 누르기만 해도 지운다
  followPointer(evt, eraseAt, function () { finishStroke(erased); });
}
