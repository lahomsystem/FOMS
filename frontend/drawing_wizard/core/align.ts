/** 여러 개를 골라 줄 맞추기. */
import { placeFloating } from '../frame/chrome';
import { markDirty } from './backup';
import { els } from './els';
import { findObj, recordUndo } from './history';
import { canSave } from './load';
import { zoom } from './menus';
import { num, shiftPoints } from './rules';
import { nodeById, rebuildAnno, selectedNodes } from './selection';
import { konvaLayer } from './stage';
import { wiz } from './state';
import { toast } from './toast';
import type { LineObject, PenObject, SheetObject } from './types';

/* ---- 줄 맞추기 막대 ----
   둘 이상 고르면 뜬다. 돌린 것은 그것을 감싸는 반듯한 네모로 맞춘다. */
export function showAlignToolbar(): void { if (!canSave || !els.alignToolbar) { return; } els.alignToolbar.hidden = false; positionAlignToolbar(); }

export function hideAlignToolbar(): void { if (els.alignToolbar) { els.alignToolbar.hidden = true; } }

export function positionAlignToolbar(): void {
  if (!els.alignToolbar || els.alignToolbar.hidden || wiz.selectedIds.length < 2) { return; }
  const nodes = selectedNodes();
  if (!nodes.length) { return; }
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  nodes.forEach(function (n) {
    const b = n.getClientRect();
    if (b.x < minX) { minX = b.x; }
    if (b.y < minY) { minY = b.y; }
    if (b.x + b.width > maxX) { maxX = b.x + b.width; }
    if (b.y + b.height > maxY) { maxY = b.y + b.height; }
  });
  const annoRect = els.anno.getBoundingClientRect();
  const screenTop = annoRect.top + minY * zoom;
  const screenBottom = annoRect.top + maxY * zoom;
  const screenLeft = annoRect.left + minX * zoom;
  const ROTATER_CLEARANCE = 34;   // 돌리는 손잡이를 가리지 않게 그만큼 더 띄운다
  placeFloatingBar(els.alignToolbar, { left: screenLeft, top: screenTop, bottom: screenBottom }, ROTATER_CLEARANCE);
}

/** 떠 있는 막대(미니 · 줄 맞추기 · 글 고치기)를 `anchor` 위에 `lift` 만큼 더 띄워 놓는다.
    열린 계산 칸이나 제품 목록이 덮은 데를 뺀, 눈에 보이는 도면 안에만 놓는다. */
export function placeFloatingBar(el: HTMLElement, anchor: { left: number; top: number; bottom: number }, lift: number): void {
  placeFloating(el, anchor, lift, els.canvas, [document.getElementById('dws-calc'), els.products]);
}

/** 점으로 놓는 것인지. 나머지는 x · y 로 놓는다. */
function hasPoints(o: SheetObject): o is LineObject | PenObject { return o.type === 'arrow' || o.type === 'line' || o.type === 'pen'; }

/** 시트에 적힌 자리를 옮긴다. 노드는 옮기지 않으니 다시 그려야 보인다. */
function shiftObjectState(o: SheetObject, dx: number, dy: number): void {
  if (dx === 0 && dy === 0) { return; }
  if (hasPoints(o)) {
    o.points = shiftPoints(o.points, dx, dy);
  } else {
    o.x = num(o.x) + dx; o.y = num(o.y) + dy;
  }
}

/** 고른 것의 줄을 맞춘다. `kind` 는 막대의 단추에 적힌 `data-align` 이다. */
export function alignSelected(kind: string | null): void {
  if (kind === 'hdistribute') { distributeSelected('h'); return; }
  if (kind === 'vdistribute') { distributeSelected('v'); return; }
  if (!canSave || wiz.selectedIds.length < 2) { return; }
  const items: { o: SheetObject; r: Konva.ClientRect }[] = [];
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  wiz.selectedIds.forEach(function (id) {
    const n = nodeById[id], o = findObj(id);
    if (!n || !o) { return; }
    const r = n.getClientRect();
    items.push({ o: o, r: r });
    if (r.x < minX) { minX = r.x; }
    if (r.y < minY) { minY = r.y; }
    if (r.x + r.width > maxX) { maxX = r.x + r.width; }
    if (r.y + r.height > maxY) { maxY = r.y + r.height; }
  });
  if (items.length < 2) { return; }
  const cx = (minX + maxX) / 2, cy = (minY + maxY) / 2;
  recordUndo();
  items.forEach(function (it) {
    const r = it.r;
    let dx = 0, dy = 0;
    switch (kind) {
      case 'left': dx = minX - r.x; break;
      case 'hcenter': dx = (cx - r.width / 2) - r.x; break;
      case 'right': dx = (maxX - r.width) - r.x; break;
      case 'top': dy = minY - r.y; break;
      case 'vcenter': dy = (cy - r.height / 2) - r.y; break;
      case 'bottom': dy = (maxY - r.height) - r.y; break;
      default: return;
    }
    shiftObjectState(it.o, Math.round(dx), Math.round(dy));
  });
  markDirty();
  rebuildAnno();
}

/** 양 끝은 두고 사이의 간격을 똑같이 맞춘다. 셋은 골라야 한다. */
function distributeSelected(axis: 'h' | 'v'): void {
  if (!canSave) { return; }
  if (wiz.selectedIds.length < 3) {
    if (wiz.selectedIds.length === 2) { toast('간격을 맞추려면 3개 이상 선택하세요', undefined); }
    return;
  }
  const horiz = (axis === 'h');
  const items: { o: SheetObject; r: Konva.ClientRect }[] = [];
  wiz.selectedIds.forEach(function (id) {
    const n = nodeById[id], o = findObj(id);
    if (!n || !o) { return; }
    items.push({ o: o, r: n.getClientRect() });
  });
  if (items.length < 3) { return; }
  items.sort(function (a, b) { return horiz ? (a.r.x - b.r.x) : (a.r.y - b.r.y); });
  const first = items[0]!.r, last = items[items.length - 1]!.r;
  let sumSize = 0;
  items.forEach(function (it) { sumSize += horiz ? it.r.width : it.r.height; });
  const span = horiz ? ((last.x + last.width) - first.x) : ((last.y + last.height) - first.y);
  const gap = (span - sumSize) / (items.length - 1);   // 자리가 모자라면 0보다 작아져 서로 겹친다
  let cursor = horiz ? first.x : first.y;
  recordUndo();
  items.forEach(function (it) {
    const r = it.r, size = horiz ? r.width : r.height;
    if (horiz) { shiftObjectState(it.o, Math.round(cursor - r.x), 0); }
    else { shiftObjectState(it.o, 0, Math.round(cursor - r.y)); }
    cursor += size + gap;
  });
  markDirty();
  rebuildAnno();
}

/** 시트에 적힌 자리와 노드를 함께 옮긴다. */
export function moveObjectBy(o: SheetObject, dx: number, dy: number): void {
  if (hasPoints(o)) {
    o.points = shiftPoints(o.points, dx, dy);
  } else {
    o.x += dx; o.y += dy;
  }
  const node = nodeById[o.id];
  if (!node) { return; }
  if (hasPoints(o)) { (node as Konva.Line).points(o.points.slice()); }
  else if (o.type === 'ellipse') { node.x(node.x() + dx); node.y(node.y() + dy); }
  else { node.x(o.x); node.y(o.y); }
  konvaLayer!.batchDraw();
}
