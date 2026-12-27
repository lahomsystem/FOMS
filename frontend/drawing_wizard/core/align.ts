// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 여러 개를 골라 줄 맞추기. */
import { markDirty } from './backup';
import { els } from './els';
import { findObj, recordUndo } from './history';
import { canSave } from './load';
import { zoom } from './menus';
import { clamp, num, shiftPoints } from './rules';
import { nodeById, rebuildAnno, selectedNodes } from './selection';
import { konvaLayer } from './stage';
import { wiz } from './state';
import { toast } from './toast';

/* ---- 정렬 툴바(다중 선택 ≥2 시 노출) ------------------------------------
   선택 객체들의 axis-aligned bbox 기준으로 각 객체 x/y(또는 arrow/line points)를 이동.
   회전 객체는 노드 getClientRect bbox 근사로 정렬(브리프 허용). state 갱신 후 rebuild 로 동기. */
export function showAlignToolbar() { if (!canSave || !els.alignToolbar) { return; } els.alignToolbar.hidden = false; positionAlignToolbar(); }

export function hideAlignToolbar() { if (els.alignToolbar) { els.alignToolbar.hidden = true; } }

export function positionAlignToolbar() {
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
  const ROTATER_CLEARANCE = 34;   // 회전 핸들 위로 띄워 앵커를 가리지 않게
  placeFloatingBar(els.alignToolbar, { left: screenLeft, top: screenTop, bottom: screenBottom }, ROTATER_CLEARANCE);
}

/** 떠 있는 막대(미니·정렬·글 편집)를 화면 끝이 아니라 '보이는 캔버스'(열린 계산 칸·제품 드로어가 덮은 몫을 뺀 칸)
    안에 놓는다 — 오른쪽 끝 그림의 막대가 계산 칸을 덮던 것(2026-10-25 평가 큼-4). wizard-chrome.js 가 없으면 예전처럼 창 안에만. */
export function placeFloatingBar(el, anchor, lift) {
  const C = window.FomsWizardChrome;
  if (C) { C.placeFloating(el, anchor, lift, els.canvas, [document.getElementById('dws-calc'), els.products]); return; }
  let top = anchor.top - el.offsetHeight - 8 - lift;
  if (top < 8) { top = anchor.bottom + 8; }
  el.style.left = clamp(anchor.left, 8, window.innerWidth - el.offsetWidth - 8) + 'px';
  el.style.top = top + 'px';
}

/** 객체 좌표를 dx/dy 만큼 평행이동(state SSOT). arrow/line 은 points, 그 외는 x/y. */
function shiftObjectState(o, dx, dy) {
  if (dx === 0 && dy === 0) { return; }
  if (o.type === 'arrow' || o.type === 'line' || o.type === 'pen') {
    o.points = shiftPoints(o.points, dx, dy);
  } else {
    o.x = num(o.x) + dx; o.y = num(o.y) + dy;
  }
}

function alignSelected(kind) {
  if (kind === 'hdistribute') { distributeSelected('h'); return; }
  if (kind === 'vdistribute') { distributeSelected('v'); return; }
  if (!canSave || wiz.selectedIds.length < 2) { return; }
  const items = [];
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  wiz.selectedIds.forEach(function (id) {
    const n = nodeById[id], o = findObj(id);
    if (!n || !o) { return; }
    const r = n.getClientRect();   // 논리 좌표 bbox(회전 포함 근사)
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
    let r = it.r, dx = 0, dy = 0;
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
  rebuildAnno();   // state 기준 재구성 + 다중 선택 복원(applySelection)
}

/** 선택 객체의 인접 간격을 균등 분배(양끝 고정). axis='h'(가로)|'v'(세로). 3개 이상 필요. */
function distributeSelected(axis) {
  if (!canSave) { return; }
  if (wiz.selectedIds.length < 3) {
    if (wiz.selectedIds.length === 2) { toast('간격을 맞추려면 3개 이상 선택하세요'); }
    return;
  }
  const horiz = (axis === 'h');
  const items = [];
  wiz.selectedIds.forEach(function (id) {
    const n = nodeById[id], o = findObj(id);
    if (!n || !o) { return; }
    items.push({ o: o, r: n.getClientRect() });   // 정렬과 동일 기준(회전 근사 bbox)
  });
  if (items.length < 3) { return; }
  // 위치(가로=x, 세로=y) 오름차순 정렬 → 양끝 고정
  items.sort(function (a, b) { return horiz ? (a.r.x - b.r.x) : (a.r.y - b.r.y); });
  const first = items[0].r, last = items[items.length - 1].r;
  let sumSize = 0;
  items.forEach(function (it) { sumSize += horiz ? it.r.width : it.r.height; });
  const span = horiz ? ((last.x + last.width) - first.x) : ((last.y + last.height) - first.y);
  const gap = (span - sumSize) / (items.length - 1);   // 인접 가장자리-가장자리 균등 간격(음수=겹침 허용)
  let cursor = horiz ? first.x : first.y;
  recordUndo();
  items.forEach(function (it) {
    const r = it.r, size = horiz ? r.width : r.height;
    if (horiz) { shiftObjectState(it.o, Math.round(cursor - r.x), 0); }
    else { shiftObjectState(it.o, 0, Math.round(cursor - r.y)); }
    cursor += size + gap;
  });
  markDirty();
  rebuildAnno();   // state 기준 재구성 + 다중 선택 복원(applySelection)
}

export function moveObjectBy(o, dx, dy) {
  const isPoints = (o.type === 'arrow' || o.type === 'line' || o.type === 'pen');
  if (isPoints) {
    o.points = shiftPoints(o.points, dx, dy);
  } else {
    o.x += dx; o.y += dy;
  }
  const node = nodeById[o.id];
  if (!node) { return; }
  if (isPoints) { node.points(o.points.slice()); }
  else if (o.type === 'ellipse') { node.x(node.x() + dx); node.y(node.y() + dy); }
  else { node.x(o.x); node.y(o.y); }
  konvaLayer.batchDraw();
}
