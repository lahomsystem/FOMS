// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도형을 끌어서 그리기. */
import { markDirty } from './backup';
import { currentSheet, findObj, recordUndo } from './history';
import { isShapeType, isStrokeType, rid } from './rules';
import { rebuildAnno, selectById } from './selection';
import { konvaLayer, pointerLogical, transformer } from './stage';
import { wiz } from './state';
import { annoMode, setAnnoMode } from './tool-mode';

export let shapeDrawActive = false; // 도형(사각·원·화살표·선) 초안 드래그 진행 중(자동 저장 억제)

let lastStrokeColor = '#000000'; // 다음 도형 기본 선 색
let lastStrokeWidth = 2; // 다음 도형 기본 선 굵기

export function updateSelectedShape(patch) {
  const o = findObj(wiz.selected);
  if (!o || !isStrokeType(o.type)) { return; }
  recordUndo();
  Object.keys(patch).forEach(function (k) { o[k] = patch[k]; });
  // 도형 기본값은 도형에서만 계승(pen 편집이 다음 도형 색/굵기로 새지 않게).
  if (isShapeType(o.type)) {
    if ('stroke' in patch) { lastStrokeColor = patch.stroke; }
    if ('strokeWidth' in patch) { lastStrokeWidth = patch.strokeWidth; }
  }
  markDirty();
  rebuildAnno();
  selectById(o.id);
}

export function startDrawShape(e) {
  const start = pointerLogical(e.evt);
  const mode = annoMode;
  let draft;
  const attrs = { stroke: lastStrokeColor, strokeWidth: lastStrokeWidth, name: 'anno-draft', listening: false };
  if (mode === 'rect') {
    draft = new Konva.Rect({ x: start.x, y: start.y, width: 1, height: 1, fill: 'rgba(0,0,0,0.001)', stroke: attrs.stroke, strokeWidth: attrs.strokeWidth, name: 'anno-draft', listening: false });
  } else if (mode === 'ellipse') {
    draft = new Konva.Ellipse({ x: start.x, y: start.y, radiusX: 1, radiusY: 1, fill: 'rgba(0,0,0,0.001)', stroke: attrs.stroke, strokeWidth: attrs.strokeWidth, name: 'anno-draft', listening: false });
  } else if (mode === 'arrow') {
    draft = new Konva.Arrow({ points: [start.x, start.y, start.x, start.y], stroke: attrs.stroke, strokeWidth: attrs.strokeWidth, fill: attrs.stroke, pointerLength: 12, pointerWidth: 12, name: 'anno-draft', listening: false });
  } else {
    draft = new Konva.Line({ points: [start.x, start.y, start.x, start.y], stroke: attrs.stroke, strokeWidth: attrs.strokeWidth, lineCap: 'round', name: 'anno-draft', listening: false });
  }
  konvaLayer.add(draft);
  transformer.moveToTop();
  shapeDrawActive = true;   // 도형 초안 진행 중 — 자동 저장 보류

  // window 레벨 네이티브 리스너: 포인터가 캔버스를 벗어났다 놓아도 그리기가 확정된다.
  function move(nativeEvt) {
    const p = constrainShapeEnd(mode, start, pointerLogical(nativeEvt), !!nativeEvt.shiftKey);
    if (mode === 'rect' || mode === 'ellipse') {
      const x = Math.min(start.x, p.x), y = Math.min(start.y, p.y);
      const w = Math.abs(p.x - start.x), h = Math.abs(p.y - start.y);
      if (mode === 'rect') { draft.setAttrs({ x: x, y: y, width: Math.max(1, w), height: Math.max(1, h) }); }
      else { draft.setAttrs({ x: x + w / 2, y: y + h / 2, radiusX: Math.max(1, w / 2), radiusY: Math.max(1, h / 2) }); }
    } else {
      draft.points([start.x, start.y, p.x, p.y]);
    }
    konvaLayer.batchDraw();
  }
  function up(nativeEvt) {
    window.removeEventListener('mousemove', move, true);
    window.removeEventListener('mouseup', up, true);
    shapeDrawActive = false;
    finishDrawShape(draft, mode, start, constrainShapeEnd(mode, start, pointerLogical(nativeEvt), !!nativeEvt.shiftKey));
  }
  window.addEventListener('mousemove', move, true);
  window.addEventListener('mouseup', up, true);
}

/* Shift+그리기 제약(포토샵): 사각형=정사각형, 타원=정원, 선/화살표=45° 단위 각도.
   draft(mousemove)와 확정(mouseup)이 같은 함수를 거쳐 미리보기=결과가 일치한다. */
function constrainShapeEnd(mode, start, p, shift) {
  if (!shift) { return p; }
  const dx = p.x - start.x, dy = p.y - start.y;
  if (mode === 'rect' || mode === 'ellipse') {
    const side = Math.max(Math.abs(dx), Math.abs(dy));
    return { x: start.x + (dx < 0 ? -side : side), y: start.y + (dy < 0 ? -side : side) };
  }
  const len = Math.sqrt(dx * dx + dy * dy);
  const ang = Math.round(Math.atan2(dy, dx) / (Math.PI / 4)) * (Math.PI / 4);
  return { x: start.x + Math.cos(ang) * len, y: start.y + Math.sin(ang) * len };
}

function finishDrawShape(draft, mode, start, end) {
  draft.destroy();
  setAnnoMode('select');
  if (!currentSheet()) { konvaLayer.batchDraw(); return; }
  const w = Math.abs(end.x - start.x), h = Math.abs(end.y - start.y);
  const dist = Math.sqrt(Math.pow(end.x - start.x, 2) + Math.pow(end.y - start.y, 2));
  const tooSmall = (mode === 'rect' || mode === 'ellipse') ? (w < 8 && h < 8) : (dist < 8);
  if (tooSmall) { konvaLayer.batchDraw(); return; }
  recordUndo();
  let o;
  if (mode === 'rect' || mode === 'ellipse') {
    o = {
      id: rid('o-'), type: mode, x: Math.round(Math.min(start.x, end.x)), y: Math.round(Math.min(start.y, end.y)),
      w: Math.round(w), h: Math.round(h), stroke: lastStrokeColor, strokeWidth: lastStrokeWidth, rotation: 0
    };
  } else {
    o = {
      id: rid('o-'), type: mode,
      points: [Math.round(start.x), Math.round(start.y), Math.round(end.x), Math.round(end.y)],
      stroke: lastStrokeColor, strokeWidth: lastStrokeWidth, rotation: 0
    };
  }
  currentSheet().objects.push(o);
  markDirty();
  rebuildAnno();
  selectById(o.id);
}
