/** 시트의 것을 그림 판에 그리고, 고른 것을 표시하기. */
import { sync as syncCalcPanel } from '../bom/panel';
import { refresh as redrawBadges } from '../part/badges';
import { hideAlignToolbar, showAlignToolbar } from './align';
import { emitCore } from './core-events';
import { passthroughToForm } from './form';
import { currentSheet, findObj } from './history';
import { canSave } from './load';
import { hideLogoPopup } from './logo';
import { hideMiniToolbar, imageRatioLock, showMiniToolbar } from './mini-toolbar';
import { buildNode } from './nodes';
import { isLockedNode } from './object-actions';
import { markPartSelectAll, refreshPartBadges } from './part-pick';
import { num } from './rules';
import { konvaLayer, pointerLogical, transformer } from './stage';
import { wiz } from './state';
import { annoMode } from './tool-mode';
import type { AnnoNode, Box, Point, SheetObject } from './types';

/** 시트에 올린 것의 id 로 찾는 노드. */
export let nodeById: Record<string, AnnoNode> = {};

/** 지금 시트의 것을 처음부터 다시 그린다. 고른 것은 남아 있는 것만 다시 고른다. */
export function rebuildAnno(): void {
  if (!konvaLayer || !transformer) { return; }
  syncCalcPanel();   // 시트가 바뀌었으면 자재표 계산 칸도 맞춘다
  redrawBadges();   // 그림 종류 딱지는 다음 그림 틀에 새 노드 자리로 옮긴다
  transformer.nodes([]);
  konvaLayer.find('.anno').forEach(function (n) { n.destroy(); });
  nodeById = {};
  const cs = currentSheet();
  if (!cs) { konvaLayer.batchDraw(); return; }
  for (const o of cs.objects || []) {
    const node = buildNode(o);
    if (node) { konvaLayer.add(node); nodeById[o.id] = node; }
  }
  konvaLayer.find('.anno').forEach(function (n) { n.draggable(canSave && annoMode === 'select' && !isLockedNode(n)); });
  transformer.moveToTop();
  konvaLayer.batchDraw();
  const restored = wiz.selectedIds.filter(function (id) { return !!nodeById[id]; });
  if (restored.length) { wiz.selectedIds = restored; applySelection(); }
  else if (wiz.selectedIds.length) { deselect(); }
  emitCore('render', undefined);
}

/* ---- 고르기 ----
   고른 것은 selectedIds 가 정한다. selected 는 그 가운데 마지막 것이다.
   selectedIds 를 바꾼 뒤에는 applySelection 을 불러 틀과 막대를 맞춘다. */
export function isMultiSelect(): boolean { return wiz.selectedIds.length > 1; }

export function selectedNodes(): AnnoNode[] {
  const out: AnnoNode[] = [];
  for (let i = 0; i < wiz.selectedIds.length; i++) {
    const n = nodeById[wiz.selectedIds[i]!];
    if (n) { out.push(n); }
  }
  return out;
}

/** 고른 것들. 고른 차례대로다. */
export function selectedObjects(): SheetObject[] {
  return wiz.selectedIds.map(findObj).filter(function (o) { return o !== null; });
}

export function selectSingle(id: string | undefined): void {
  if (id === undefined || !nodeById[id]) { deselect(); return; }
  wiz.selectedIds = [id];
  applySelection();
}

/** 골랐으면 빼고, 고르지 않았으면 더한다. */
export function toggleInSelection(id: string | undefined): void {
  if (id === undefined || !nodeById[id]) { return; }
  const i = wiz.selectedIds.indexOf(id);
  if (i === -1) { wiz.selectedIds = wiz.selectedIds.concat([id]); }
  else { wiz.selectedIds = wiz.selectedIds.slice(0, i).concat(wiz.selectedIds.slice(i + 1)); }
  applySelection();
}

/** 하나만 고른다. */
export function selectById(id: string): void { selectSingle(id); }

/** 크기를 바꾸는 손잡이. 네 귀퉁이에만 둔다. */
const CORNERS = ['top-left', 'top-right', 'bottom-left', 'bottom-right'];

function frameNothing(frame: Konva.Transformer): void {
  frame.shouldOverdrawWholeArea(false);
  frame.nodes([]);
  hideMiniToolbar();
  hideAlignToolbar();
  hideLogoPopup();
}

/** 하나를 두른다. 잠근 것은 잠금을 풀 수 있게 고르기만 되고, 모양이 여럿인 글은 크기를 바꾸지 못한다. */
function frameOne(frame: Konva.Transformer, node: AnnoNode): void {
  const o = findObj(node.getAttr('objId'));
  const isRich = o?.type === 'text' && !!o.runs?.length;
  const locked = isLockedNode(node);
  frame.shouldOverdrawWholeArea(false);
  frame.keepRatio(node.getAttr('annoType') === 'image' ? imageRatioLock : false);
  frame.enabledAnchors((isRich || locked) ? [] : CORNERS);
  frame.rotateEnabled(!locked);
  frame.nodes([node]);
  frame.moveToTop();
  hideAlignToolbar();
  showMiniToolbar(node);
}

/** 여럿을 한 틀로 두른다. 틀 안 어디를 끌어도 함께 움직인다. 잠근 것이 섞이면 옮기거나 바꾸지 못한다.
    모양이 여럿인 글은 크기를 바꿔도 제 폭으로 돌아간다. */
function frameMany(frame: Konva.Transformer, nodes: AnnoNode[]): void {
  const anyLocked = nodes.some(isLockedNode);
  frame.shouldOverdrawWholeArea(!anyLocked);
  frame.keepRatio(false);
  frame.enabledAnchors(anyLocked ? [] : CORNERS);
  frame.rotateEnabled(!anyLocked);
  frame.nodes(nodes);
  frame.moveToTop();
  hideMiniToolbar();
  showAlignToolbar();
}

/** 고른 것에 틀을 두르고 막대를 띄운다. 하나면 미니 막대, 여럿이면 줄 맞추기 막대다. */
export function applySelection(): void {
  const nodes = selectedNodes();
  if (nodes.length !== wiz.selectedIds.length) {   // 그사이 없어진 것은 뺀다
    wiz.selectedIds = nodes.map(function (n) { return n.getAttr('objId')!; });
  }
  wiz.selected = wiz.selectedIds.length ? wiz.selectedIds[wiz.selectedIds.length - 1]! : null;
  refreshPartBadges();   // 하나만 고른 그림은 미니 막대가 같은 글을 보이므로 딱지를 숨긴다
  if (!transformer) { return; }
  if (!nodes.length) { frameNothing(transformer); }
  else if (nodes.length === 1) { frameOne(transformer, nodes[0]!); }
  else { frameMany(transformer, nodes); }
  konvaLayer?.batchDraw();
}

export function deselect(): void {
  wiz.selectedIds = [];
  wiz.selected = null;
  refreshPartBadges();   // 하나만 골라 숨겼던 딱지를 다시 보인다
  if (transformer) { transformer.shouldOverdrawWholeArea(false); transformer.nodes([]); }
  hideMiniToolbar();
  hideAlignToolbar();
  hideLogoPopup();
  if (konvaLayer) { konvaLayer.batchDraw(); }
}

/** 다시 그린 뒤 `ids` 를 고른다. */
export function reselect(ids: string[]): void {
  rebuildAnno();
  wiz.selectedIds = ids.filter(function (id) { return !!nodeById[id]; });
  applySelection();
}

/** 지금 시트의 것을 모두 고른다(Ctrl+A). */
export function selectAllOnSheet(): void {
  const cs = currentSheet();
  if (!cs) { return; }
  const ids = (cs.objects || []).map(function (o) { return o.id; }).filter(function (id) { return !!nodeById[id]; });
  if (!ids.length) { deselect(); return; }
  wiz.selectedIds = ids;
  applySelection();
  markPartSelectAll();   // 모두 고른 채로 숫자키를 눌러도 종류가 한꺼번에 바뀌지 않게 한다
}

/** 끌어서 고르는 네모를 그림 판에 올린다. */
function addMarquee(at: Point): Konva.Rect {
  const rect = new Konva.Rect({
    x: at.x, y: at.y, width: 0, height: 0,
    fill: 'rgba(28,98,214,0.08)', stroke: '#1c62d6', strokeWidth: 1,
    dash: [4, 3], name: 'anno-marquee', listening: false
  });
  konvaLayer!.add(rect);
  transformer!.moveToTop();
  return rect;
}

/** 네모를 `from` 과 `to` 를 마주 보는 귀퉁이로 삼아 늘린다. */
function stretchMarquee(rect: Konva.Rect, from: Point, to: Point): void {
  rect.setAttrs({ x: Math.min(from.x, to.x), y: Math.min(from.y, to.y), width: Math.abs(to.x - from.x), height: Math.abs(to.y - from.y) });
  konvaLayer!.batchDraw();
}

/** 네모를 지우고 그 안에 걸친 것을 고른다. `additive` 면 이미 고른 것에 더한다. */
function pickInMarquee(rect: Konva.Rect, additive: boolean): void {
  const box = { x: rect.x(), y: rect.y(), w: rect.width(), h: rect.height() };
  rect.destroy();
  konvaLayer!.batchDraw();
  const hits = marqueeHits(box);
  const before = additive ? wiz.selectedIds : [];
  wiz.selectedIds = before.concat(hits.filter(function (id) { return before.indexOf(id) === -1; }));
  applySelection();
}

/** 빈 데를 누르고 끌면 네모에 걸친 것을 고른다. Shift · Ctrl · Cmd 를 누른 채면 이미 고른 것에 더한다.
    4px 도 움직이지 않았으면 그냥 누른 것으로 보고, 고른 것을 풀고 밑의 양식 칸을 누른 것으로 넘긴다. */
export function startMarqueeSelect(e: Konva.KonvaEvent<MouseEvent>): void {
  const devt = e.evt;
  const from = pointerLogical(devt);
  const startX = num(devt.clientX), startY = num(devt.clientY);
  const additive = !!(devt.shiftKey || devt.ctrlKey || devt.metaKey);
  let rect: Konva.Rect | null = null;   // 4px 넘게 움직인 뒤에 생긴다
  function move(evt: MouseEvent): void {
    if (!rect) {
      if (Math.abs(num(evt.clientX) - startX) < 4 && Math.abs(num(evt.clientY) - startY) < 4) { return; }
      devt.preventDefault();   // 끄는 동안 글이 골라지지 않게 한다
      rect = addMarquee(from);
    }
    evt.preventDefault();
    stretchMarquee(rect, from, pointerLogical(evt));
  }
  function up(evt: MouseEvent): void {
    window.removeEventListener('mousemove', move, true);
    window.removeEventListener('mouseup', up, true);
    if (rect) { pickInMarquee(rect, additive); return; }
    deselect();
    passthroughToForm(evt);
  }
  window.addEventListener('mousemove', move, true);
  window.addEventListener('mouseup', up, true);
}

/** 네모(도면 좌표)에 조금이라도 걸친 것들의 id. 잠근 것은 뺀다. */
function marqueeHits(box: Box): string[] {
  const out: string[] = [];
  const objs = currentSheet()?.objects || [];
  objs.forEach(function (o) {
    const n = nodeById[o.id];
    if (!n || o.locked) { return; }
    const r = n.getClientRect();
    if (r.x < box.x + box.w && r.x + r.width > box.x && r.y < box.y + box.h && r.y + r.height > box.y) {
      out.push(o.id);
    }
  });
  return out;
}
