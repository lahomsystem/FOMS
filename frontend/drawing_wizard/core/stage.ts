/** 그림 판을 만들고 끌기 · 크기 바꾸기를 잇기. */
import { attach } from '../image/zoom-sharp';
import { positionAlignToolbar } from './align';
import { markDirty } from './backup';
import { STAGE_H, STAGE_W } from './config';
import { emitCore } from './core-events';
import { els } from './els';
import { currentSheet, findObj, recordUndo } from './history';
import { canSave } from './load';
import { zoom } from './menus';
import { positionMiniToolbar } from './mini-toolbar';
import { isPresetPlaceholder } from './new-sheet';
import { applyLiveTransform, commitNode } from './node-size';
import { buildNode } from './nodes';
import { eyedropArmed, isLockedNode, pickEyedropColor } from './object-actions';
import { lastPointerType, onStagePointerDown } from './pen-draw';
import { onStageDblClick, onStageMouseDown } from './pointer';
import { rid } from './rules';
import { isMultiSelect, nodeById, rebuildAnno, selectSingle, selectedNodes, toggleInSelection } from './selection';
import { wiz } from './state';
import { startEditText } from './text-edit';
import { toast } from './toast';
import { annoMode } from './tool-mode';
import type { AnnoNode, Point, SheetObject } from './types';

/* 그림 판. `createKonva` 가 만들고, 그 전에는 없다. */
export let konvaStage: Konva.Stage | null = null;
export let konvaLayer: Konva.Layer | null = null;
/** 고른 것을 두르는 틀. 크기를 바꾸고 돌리는 손잡이가 달려 있다. */
export let transformer: Konva.Transformer | null = null;
/** 크게 봐도 또렷하도록 배율에 맞춰 그림 판의 해상도를 바꾼다. */
export let zoomSharp: { zoom(z: number): void } | null = null;

/** 누른 채로 눌렀거나 끈 글쇠. 코드로 부른 일에는 브라우저가 준 것이 없어 모두 비어 있다. */
type HeldKeys = Partial<Pick<MouseEvent, 'shiftKey' | 'ctrlKey' | 'metaKey' | 'altKey'>>;

/** 그림 판을 만들고 판 전체에 걸리는 일을 잇는다. */
export function createKonva(): void {
  konvaStage = new Konva.Stage({ container: els.anno, width: STAGE_W, height: STAGE_H });
  konvaLayer = new Konva.Layer();
  konvaStage.add(konvaLayer);
  zoomSharp = attach(konvaStage);
  zoomSharp.zoom(zoom);

  transformer = new Konva.Transformer({
    rotateEnabled: true,
    keepRatio: false,
    enabledAnchors: ['top-left', 'top-right', 'bottom-left', 'bottom-right'],
    anchorSize: 10,
    anchorStroke: '#1c62d6',
    anchorFill: '#ffffff',
    borderStroke: '#1c62d6',
    borderStrokeWidth: 1.5,
    rotateAnchorOffset: 24,
    rotationSnaps: [0, 45, 90, 135, 180, 225, 270, 315],
    rotationSnapTolerance: 6,
    // 비율을 잠근 그림은 늘 비율대로 커지고, 나머지는 Shift 를 누르는 동안만 비율대로 커진다.
    shiftBehavior: 'default',
    ignoreStroke: true
  });
  konvaLayer.add(transformer);

  konvaStage.on('mousedown', onStageMouseDown);
  konvaStage.on('pointerdown', onStagePointerDown);   // 펜으로 긋기. 손가락인지 펜인지도 여기서 가린다
  konvaStage.on('dblclick', onStageDblClick);
  konvaStage.on('mousemove', onStageAltHover);
  wireTransformerGroup();
}

/* Alt 를 누른 채 그림이나 여럿을 고른 틀 위에 있으면 복사 커서를 보인다. 끌면 사본이 생긴다는 뜻이다.
   크기 · 회전 손잡이는 끌어도 사본이 생기지 않으니 뺀다. 커서를 둔 채 Alt 를 누르거나 떼면 글쇠 쪽에서 다시 맞춘다. */
let altHoverAnno = false;

function onStageAltHover(e: Konva.KonvaEvent): void {
  const t = e.target;
  const p = t && t.getParent ? t.getParent() : null;
  altHoverAnno = !!(t && t !== konvaStage && (t.hasName('anno') || (p && p.hasName('anno')) ||
    (p === transformer && t.hasName('back'))));
  syncAltCopyCursor(!!(e.evt && e.evt.altKey));
}

export function syncAltCopyCursor(altDown: boolean): void {
  if (!els.anno) { return; }
  els.anno.classList.toggle('dws-alt-copy', !!(canSave && altDown && altHoverAnno && annoMode === 'select'));
}

/** 여럿을 함께 끌고 크기를 바꾸고 돌리는 일. 하나만 골랐을 때는 `wireNode` 가 하므로 여기서는 하지 않는다. */
function wireTransformerGroup(): void {
  // 여럿을 고른 틀의 빈 곳을 끌면 뒤판이 끌리고 고른 것들이 따라온다. 그때도 Shift 로 한 방향만 끌 수 있게 한다.
  const back = transformer!.findOne('.back');
  if (back) { wireAxisLock(back); }
  transformer!.on('dragstart', function (e) {
    if (!isMultiSelect()) { return; }
    if (lastPointerType === 'touch') { transformer!.stopDrag(); return; }   // 손가락은 화면을 옮기는 데 쓴다
    wiz.dragActive = true;
    if (e && e.evt && e.evt.altKey) { startAltDuplicate(wiz.selectedIds.slice()); }   // Alt 를 누른 채 끌면 제자리에 사본을 남긴다
    else { recordUndo(); }
  });
  transformer!.on('dragmove', function () { if (!isMultiSelect()) { return; } positionAlignToolbar(); });
  transformer!.on('dragend', function () {
    altDupArmed = false;
    if (!isMultiSelect()) { return; }
    wiz.dragActive = false;
    selectedNodes().forEach(commitNode);
    transformer!.forceUpdate();             // 선과 화살표는 적으면서 점과 자리를 새로 잡으니 틀을 다시 잰다
    positionAlignToolbar();
    emitMoved(selectedNodes());
  });
  transformer!.on('transformstart', function () { if (!isMultiSelect()) { return; } wiz.dragActive = true; recordUndo(); });
  transformer!.on('transform', function () { if (!isMultiSelect()) { return; } positionAlignToolbar(); });
  transformer!.on('transformend', function () {
    if (!isMultiSelect()) { return; }
    wiz.dragActive = false;
    const nodes = selectedNodes();
    nodes.forEach(commitNode);
    rebuildAnno();   // 적은 값대로 다시 그리고, 고른 것도 다시 고른다
    emitMoved(nodes);
  });
}

/** 화면에서 누른 자리를 도면 좌표로 바꾼다. */
export function pointerLogical(evt: { clientX: number; clientY: number }): Point {
  const rect = els.anno.getBoundingClientRect();
  return { x: (evt.clientX - rect.left) / zoom, y: (evt.clientY - rect.top) / zoom };
}

/* Shift 를 누른 채 끌면 더 많이 움직인 쪽으로만 옮긴다.
   끄는 자리를 정하는 함수(dragBoundFunc)는 글쇠를 알 수 없어 창에서 따로 살핀다. */
let shiftHeld = false;

/** Shift 를 누르고 있는지 살피기 시작한다. 다른 듣기가 막아도 알 수 있게 가장 먼저 부른다. */
export function watchShift(): void {
  (['keydown', 'keyup', 'pointermove', 'pointerdown'] as const).forEach(function (t) {
    window.addEventListener(t, function (e) { shiftHeld = !!e.shiftKey; syncShiftRotationSnaps(); }, true);
  });
  window.addEventListener('blur', function () { shiftHeld = false; syncShiftRotationSnaps(); });
}

/* 돌리면 45도 배수 근처(6도 안)에서 멈춘다. Shift 를 누르는 동안에는 늘 15도씩 돈다. */
const ROTATION_SNAPS_DEFAULT = [0, 45, 90, 135, 180, 225, 270, 315];
const ROTATION_SNAPS_SHIFT = Array.from({ length: 24 }, function (_, i) { return i * 15; });

let shiftSnapActive = false;

function syncShiftRotationSnaps(): void {
  if (!transformer || shiftSnapActive === shiftHeld) { return; }
  shiftSnapActive = shiftHeld;
  transformer.rotationSnaps(shiftHeld ? ROTATION_SNAPS_SHIFT : ROTATION_SNAPS_DEFAULT);
  transformer.rotationSnapTolerance(shiftHeld ? 7.5 : 6);
}

function wireAxisLock(node: Konva.Node): void {
  // 6px 넘게 움직였을 때 방향을 정하고 끝까지 지킨다. 비스듬히 끌 때 방향이 자꾸 바뀌어 튀지 않게 한다.
  // Shift 를 떼면 방향을 풀고, 다시 누르면 새로 정한다.
  node.on('dragstart.axislock', function () { node.setAttr('dragStartAbs', node.absolutePosition()); node.setAttr('dragAxis', null); });
  node.on('dragend.axislock', function () { node.setAttr('dragStartAbs', null); node.setAttr('dragAxis', null); });
  node.dragBoundFunc(function (pos) {
    const s = node.getAttr('dragStartAbs');
    if (!shiftHeld || !s) { node.setAttr('dragAxis', null); return pos; }
    let axis = node.getAttr('dragAxis');
    if (!axis) {
      const dx = Math.abs(pos.x - s.x), dy = Math.abs(pos.y - s.y);
      if (Math.max(dx, dy) < 6) { return { x: s.x, y: s.y }; }
      axis = dx >= dy ? 'x' : 'y';
      node.setAttr('dragAxis', axis);
    }
    return axis === 'x' ? { x: pos.x, y: s.y } : { x: s.x, y: pos.y };
  });
}

/** 라벨만 있는 자재 자리표는 한 번 눌러 바로 아랫줄부터 적게 한다. 끌었거나 글쇠를 누른 채면 하지 않는다. */
function openPlaceholder(node: AnnoNode, e: Konva.KonvaEvent): void {
  if (annoMode !== 'select' || eyedropArmed || isMultiSelect() || isLockedNode(node)) { return; }
  if (hasHeldKey(e.evt || {})) { return; }
  if (!isPresetPlaceholder(findObj(node.getAttr('objId')))) { return; }
  e.cancelBubble = true;
  startEditText(node, false, true);
}

function hasHeldKey(devt: HeldKeys): boolean { return !!(devt.shiftKey || devt.ctrlKey || devt.metaKey || devt.altKey); }

/** 노드 하나를 고르고 끌고 크기를 바꾸는 일을 잇는다. */
export function wireNode(node: AnnoNode): void {
  if (!canSave) { return; }
  wireAxisLock(node);
  node.on('mousedown', function (e) {
    if (annoMode !== 'select') { return; }   // 그리는 중이면 판이 받는다
    e.cancelBubble = true;
    const id = node.getAttr('objId');
    if (eyedropArmed) { pickEyedropColor(id); return; }   // 스포이트는 고른 것을 바꾸지 않고 색만 가져온다
    const devt: HeldKeys = e.evt || {};
    // Shift · Ctrl · Cmd 를 누른 채 누르면 더 고르거나 빼고, 그냥 누르면 하나만 고른다.
    if (devt.shiftKey || devt.ctrlKey || devt.metaKey) { toggleInSelection(id); }
    else { selectSingle(id); }
  });
  node.on('click tap', function (e) { openPlaceholder(node, e); });
  // 아래는 하나만 골랐을 때의 일이다. 여럿을 골랐을 때는 `wireTransformerGroup` 이 한다.
  node.on('dragstart', function (e) {
    if (annoMode !== 'select') { node.stopDrag(); return; }
    if (isLockedNode(node)) { node.stopDrag(); return; }   // 잠근 것은 옮기지 않는다
    if (lastPointerType === 'touch') { node.stopDrag(); return; }   // 손가락은 화면을 옮기고 넓히는 데만 쓴다
    const alt = !!(e && e.evt && e.evt.altKey);
    if (isMultiSelect()) { if (alt) { startAltDuplicate(wiz.selectedIds.slice()); } return; }
    wiz.dragActive = true;
    if (alt) { startAltDuplicate([node.getAttr('objId')!]); }   // Alt 를 누른 채 끌면 제자리에 사본을 남긴다
    else { recordUndo(); }
  });
  node.on('dragmove', function () { if (isMultiSelect()) { return; } positionMiniToolbar(); });
  node.on('dragend', function () { altDupArmed = false; if (isMultiSelect()) { return; } wiz.dragActive = false; commitNode(node); emitMoved([node]); });
  node.on('transformstart', function () { if (isMultiSelect()) { return; } wiz.dragActive = true; recordUndo(); });
  node.on('transform', function () { if (isMultiSelect()) { return; } applyLiveTransform(node); positionMiniToolbar(); });
  node.on('transformend', function () { if (isMultiSelect()) { return; } wiz.dragActive = false; commitNode(node); emitMoved([node]); });
}

/** 사람이 그림이나 글을 끌거나 크기를 바꾸거나 돌린 뒤에 알린다. 저절로 놓는 화면(v2)은 옮긴 것을 그 자리에 두고 나머지를 다시 놓는다.
    끌기를 시작할 때 되돌릴 사본을 남겼으니 여기서는 남기지 않는다. 도형과 펜만 옮긴 것은 알리지 않는다. */
function emitMoved(nodes: AnnoNode[]): void {
  const ids = (nodes || []).map(function (n) { return n.getAttr('objId'); }).filter(function (id) {
    const o = findObj(id);
    return !!o && (o.type === 'image' || o.type === 'text');
  });
  if (ids.length) { emitCore('moved', { ids: ids }); }
}

/* ---- Alt 를 누른 채 끌면 사본 남기기 ----
   제자리에 사본을 남기고, 끄는 쪽은 원래 id 그대로 움직인다. 사본은 한 층 아래에 놓인다.
   되돌릴 사본은 끌기 전에 한 번만 남겨, 한 번 되돌리면 사본과 옮긴 것이 함께 돌아온다.
   여럿을 끌면 노드와 틀이 저마다 끌기 시작을 알리므로 altDupArmed 로 한 번만 하고, 다 끌면 푼다. */
let altDupArmed = false;

function startAltDuplicate(ids: string[]): void {
  if (altDupArmed) { return; }
  altDupArmed = true;
  recordUndo();
  const cs = currentSheet();
  if (!cs) { return; }
  const objs = cs.objects || (cs.objects = []);
  if (objs.length + ids.length > 200) { toast('한 시트의 객체가 200개를 넘어 복제할 수 없습니다.', undefined); return; }
  const nodes: Record<string, AnnoNode> = nodeById;
  ids.forEach(function (id) {
    const node = nodes[id];
    let idx = -1;
    for (let i = 0; i < objs.length; i++) { if (objs[i]!.id === id) { idx = i; break; } }
    if (idx === -1 || !node) { return; }
    const o: SheetObject = JSON.parse(JSON.stringify(objs[idx]));   // 시트에는 끌기 전 자리가 그대로 있다
    o.id = rid('o-');
    objs.splice(idx, 0, o);   // 끄는 것 바로 아래 층
    const n = buildNode(o);
    if (!n) { return; }
    konvaLayer!.add(n);
    n.zIndex(node.zIndex());   // 끄는 것이 한 칸 위로 밀려 사본 위에 보인다
    n.draggable(canSave);
    nodes[o.id] = n;
  });
  transformer!.moveToTop();
  konvaLayer!.batchDraw();
  markDirty();
}
