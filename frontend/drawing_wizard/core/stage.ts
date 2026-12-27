// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 그림 판을 만들고 끌기 · 크기 바꾸기를 잇기. */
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

/* Konva 런타임 상태 */
export let konvaStage = null;
export let konvaLayer = null;
export let transformer = null;
export let zoomSharp = null; // 확대해도 또렷하게 — 배율에 맞춰 캔버스 해상도(zoom-sharp.js)

/** Konva Stage/Layer/Transformer 생성 + 스테이지 레벨 이벤트 배선. */
export function createKonva() {
  konvaStage = new Konva.Stage({ container: els.anno, width: STAGE_W, height: STAGE_H });
  konvaLayer = new Konva.Layer();
  konvaStage.add(konvaLayer);
  if (window.FomsZoomSharp) { zoomSharp = window.FomsZoomSharp.attach(konvaStage); zoomSharp.zoom(zoom); }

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
    // Shift+코너 리사이즈 = 비율 유지(포토샵). Konva 'default' = keepRatio() || shiftKey
    // → 이미지 비율 잠금(keepRatio true)은 그대로, 그 외엔 Shift 누르는 동안만 비율 고정.
    shiftBehavior: 'default',
    ignoreStroke: true
  });
  konvaLayer.add(transformer);

  konvaStage.on('mousedown', onStageMouseDown);
  konvaStage.on('pointerdown', onStagePointerDown);   // 펜슬/마우스 프리핸드 + 입력종류 추적(팜 리젝션)
  konvaStage.on('dblclick', onStageDblClick);
  konvaStage.on('mousemove', onStageAltHover);
  wireTransformerGroup();
}

/* Alt 를 누른 채 객체(또는 다중 선택 박스) 위에 있으면 복사 커서 — Alt+드래그 복제 신호.
   리사이즈/회전 앵커는 제외(Alt 로 복제되지 않는다). Alt 누름/뗌은 keydown/keyup 이 다시 맞춘다. */
let altHoverAnno = false;

function onStageAltHover(e) {
  const t = e.target;
  const p = t && t.getParent ? t.getParent() : null;
  altHoverAnno = !!(t && t !== konvaStage && (t.hasName('anno') || (p && p.hasName('anno')) ||
    (p === transformer && t.hasName('back'))));
  syncAltCopyCursor(!!(e.evt && e.evt.altKey));
}

function syncAltCopyCursor(altDown) {
  if (!els.anno) { return; }
  els.anno.classList.toggle('dws-alt-copy', !!(canSave && altDown && altHoverAnno && annoMode === 'select'));
}

/** 다중 선택(그룹) 이동/변형 배선 — 단일 선택은 노드별 핸들러(wireNode) 소관.
   shouldOverdrawWholeArea(true) 로 그룹 bbox 영역 드래그=전체 함께 이동, 코너 앵커=그룹 리사이즈/회전.
   각 핸들러는 isMultiSelect() 게이트로 단일 선택 경로(노드 핸들러)와 이중 처리를 회피한다. */
function wireTransformerGroup() {
  // 다중 선택 박스(빈 곳) 드래그는 Konva 가 'back' 사각형을 끌고 노드들을 따라 붙인다 — 그 첫 이동도 축 고정.
  const back = transformer.findOne('.back');
  if (back) { wireAxisLock(back); }
  transformer.on('dragstart', function (e) {
    if (!isMultiSelect()) { return; }
    if (lastPointerType === 'touch') { transformer.stopDrag(); return; }   // 손가락 그룹 드래그 금지(팜 리젝션)
    wiz.dragActive = true;
    if (e && e.evt && e.evt.altKey) { startAltDuplicate(wiz.selectedIds.slice()); }   // Alt+드래그 = 제자리 복제
    else { recordUndo(); }
  });
  transformer.on('dragmove', function () { if (!isMultiSelect()) { return; } positionAlignToolbar(); });
  transformer.on('dragend', function () {
    altDupArmed = false;
    if (!isMultiSelect()) { return; }
    wiz.dragActive = false;
    selectedNodes().forEach(commitNode);   // commitNode 내부 markDirty
    transformer.forceUpdate();             // arrow/line commit 이 노드 내부(points/position) 재설정 → 박스 재계산
    positionAlignToolbar();
    emitMoved(selectedNodes());
  });
  transformer.on('transformstart', function () { if (!isMultiSelect()) { return; } wiz.dragActive = true; recordUndo(); });
  transformer.on('transform', function () { if (!isMultiSelect()) { return; } positionAlignToolbar(); });
  transformer.on('transformend', function () {
    if (!isMultiSelect()) { return; }
    wiz.dragActive = false;
    const nodes = selectedNodes();
    nodes.forEach(commitNode);   // commitNode 가 residual scale 를 치수로 baking
    rebuildAnno();   // state 기준 재구성(런텍스트 스냅 정리) + 다중 선택 복원
    emitMoved(nodes);
  });
}

/** 네이티브 이벤트 → 스테이지 논리 좌표(줌 역보정). */
export function pointerLogical(evt) {
  const rect = els.anno.getBoundingClientRect();
  return { x: (evt.clientX - rect.left) / zoom, y: (evt.clientY - rect.top) / zoom };
}

/** 선택/드래그/변형 이벤트 공통 배선. */
/* Shift+드래그 = 수평/수직 고정 이동(포토샵). 시작점에서 더 많이 움직인 축만 남긴다.
   dragBoundFunc 에는 이벤트가 없어 Shift 상태를 전역 키/포인터 이벤트로 추적한다. */
let shiftHeld = false;

/* Shift+회전 = 15° 단위 스냅(포토샵). 평소엔 45° 배수(허용 6°), Shift 누르는 동안만 15° 배수(허용 7.5° = 항상 스냅). */
const ROTATION_SNAPS_DEFAULT = [0, 45, 90, 135, 180, 225, 270, 315];
const ROTATION_SNAPS_SHIFT = [];

let shiftSnapActive = false;

function syncShiftRotationSnaps() {
  if (!transformer || shiftSnapActive === shiftHeld) { return; }
  shiftSnapActive = shiftHeld;
  transformer.rotationSnaps(shiftHeld ? ROTATION_SNAPS_SHIFT : ROTATION_SNAPS_DEFAULT);
  transformer.rotationSnapTolerance(shiftHeld ? 7.5 : 6);
}

function wireAxisLock(node) {
  // 축은 한 번 정하면(6px 이상 움직인 뒤) 드래그 끝까지 유지 — 대각선 근처에서 축이 뒤바뀌며 튀는 것 방지.
  // Shift 를 떼면 축 선택을 풀어 다시 누를 때 새로 정한다.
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

export function wireNode(node) {
  if (!canSave) { return; }
  wireAxisLock(node);
  node.on('mousedown', function (e) {
    if (annoMode !== 'select') { return; }   // 그리기 모드면 스테이지 핸들러가 처리
    e.cancelBubble = true;
    const id = node.getAttr('objId');
    if (eyedropArmed) { pickEyedropColor(id); return; }   // 스포이트: 선택 변경 없이 색만 가져온다
    const devt = e.evt || {};
    // Shift/Ctrl/Cmd+클릭 = 선택 토글(추가/제거), 일반 클릭 = 단일 선택.
    if (devt.shiftKey || devt.ctrlKey || devt.metaKey) { toggleInSelection(id); }
    else { selectSingle(id); }
  });
  // 프리셋 자리표는 클릭(끌지 않은 클릭) 한 번으로 라벨 아랫줄 입력을 시작한다.
  node.on('click tap', function (e) {
    if (annoMode !== 'select' || eyedropArmed || isMultiSelect() || isLockedNode(node)) { return; }
    const devt = e.evt || {};
    if (devt.shiftKey || devt.ctrlKey || devt.metaKey || devt.altKey) { return; }
    if (!isPresetPlaceholder(findObj(node.getAttr('objId')))) { return; }
    e.cancelBubble = true;
    startEditText(node, false, true);
  });
  // 아래 드래그/변형 핸들러는 단일 선택 전용 — 다중(그룹)은 transformer 레벨 핸들러가 처리.
  node.on('dragstart', function (e) {
    if (annoMode !== 'select') { node.stopDrag(); return; }
    if (isLockedNode(node)) { node.stopDrag(); return; }   // 잠금 객체는 이동 불가
    if (lastPointerType === 'touch') { node.stopDrag(); return; }   // 손가락 드래그 금지(팜 리젝션 — 손가락=이동/핀치 전용)
    const alt = !!(e && e.evt && e.evt.altKey);
    if (isMultiSelect()) { if (alt) { startAltDuplicate(wiz.selectedIds.slice()); } return; }
    wiz.dragActive = true;
    if (alt) { startAltDuplicate([node.getAttr('objId')]); }   // Alt+드래그 = 제자리 복제(포토샵)
    else { recordUndo(); }
  });
  node.on('dragmove', function () { if (isMultiSelect()) { return; } positionMiniToolbar(); });
  node.on('dragend', function () { altDupArmed = false; if (isMultiSelect()) { return; } wiz.dragActive = false; commitNode(node); emitMoved([node]); });
  node.on('transformstart', function () { if (isMultiSelect()) { return; } wiz.dragActive = true; recordUndo(); });
  node.on('transform', function () { if (isMultiSelect()) { return; } applyLiveTransform(node); positionMiniToolbar(); });
  node.on('transformend', function () { if (isMultiSelect()) { return; } wiz.dragActive = false; commitNode(node); emitMoved([node]); });
}

/** 사람이 그림 · 글자를 끌거나 크기를 바꾸거나 돌리기를 마쳤다 — V2 자동 배치 모드는 고정이 된 그 그림을 비켜 나머지를 다시 놓고
    (v2-shell.js), 칸 머리 위 글자(자재표 · 특이 · 강조)는 고정한다(v2-text.js — 2026-10-28). 되돌리기는 끌기 시작이 남긴 한 번.
    도형 · 펜만 옮긴 것은 알리지 않는다. */
function emitMoved(nodes) {
  const ids = (nodes || []).map(function (n) { return n.getAttr('objId'); }).filter(function (id) {
    const o = findObj(id);
    return !!o && (o.type === 'image' || o.type === 'text');
  });
  if (ids.length) { emitCore('moved', { ids: ids }); }
}

/* ---- Alt+드래그 복제(포토샵 방식) -----------------------------------------
   Alt(맥 Option)를 누른 채 객체(텍스트·이미지·도형 전부)를 끌기 시작하면 제자리에 복제본을
   남기고, 끄는 쪽은 그대로 이동한다. 끄는 노드는 원본 id 를 유지하고 복제본은 한 층 아래에
   놓이므로 화면·저장 결과는 포토샵 Alt+드래그와 같다. recordUndo 를 복제 전에 한 번만
   찍어 Ctrl+Z 한 번에 복제+이동이 함께 되돌려진다. 다중 선택은 노드·transformer dragstart 가
   같은 제스처에서 둘 다 올 수 있어 altDupArmed 로 한 번만 처리하고 dragend 에서 푼다. */
let altDupArmed = false;

function startAltDuplicate(ids) {
  if (altDupArmed) { return; }
  altDupArmed = true;
  recordUndo();
  const cs = currentSheet();
  if (!cs) { return; }
  const objs = cs.objects || (cs.objects = []);
  if (objs.length + ids.length > 200) { toast('한 시트의 객체가 200개를 넘어 복제할 수 없습니다.'); return; }
  ids.forEach(function (id) {
    const node = nodeById[id];
    let idx = -1;
    for (let i = 0; i < objs.length; i++) { if (objs[i].id === id) { idx = i; break; } }
    if (idx === -1 || !node) { return; }
    const o = JSON.parse(JSON.stringify(objs[idx]));   // state 는 드래그 전 위치 그대로
    o.id = rid('o-');
    objs.splice(idx, 0, o);   // 원본 바로 아래 층
    const n = buildNode(o);
    if (!n) { return; }
    konvaLayer.add(n);
    n.zIndex(node.zIndex());   // 끄는 원본이 위로 한 칸 밀려 복제본 위에 보인다
    n.draggable(canSave);
    nodeById[o.id] = n;
  });
  transformer.moveToTop();
  konvaLayer.batchDraw();
  markDirty();
}
