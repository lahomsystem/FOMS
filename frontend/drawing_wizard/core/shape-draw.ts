/** 도형을 끌어서 그리기. */
import { markDirty } from './backup';
import { currentSheet, findObj, recordUndo } from './history';
import { isShapeType, isStrokeType, rid } from './rules';
import { rebuildAnno, selectById } from './selection';
import { konvaLayer, pointerLogical, transformer } from './stage';
import { wiz } from './state';
import { annoMode, setAnnoMode } from './tool-mode';
import type { LineObject, Point, ShapeObject, Stroke } from './types';

type BoxMode = ShapeObject['type'];
type ShapeMode = BoxMode | LineObject['type'];

/** 끄는 동안 보여 주는 도형. 놓으면 치우고 시트에 진짜를 넣는다. */
interface Draft { node: Konva.Shape; stretch(to: Point): void }

export let shapeDrawActive = false; // 도형을 끌어 그리는 중. 끝날 때까지 자동 저장을 미룬다

let lastStrokeColor = '#000000'; // 다음 도형의 선 색
let lastStrokeWidth = 2; // 다음 도형의 선 굵기

function isBox(mode: ShapeMode): mode is BoxMode { return mode === 'rect' || mode === 'ellipse'; }

/** 고른 도형이나 획의 선을 바꾼다. 도형이면 다음에 그릴 도형도 이 선을 따른다. */
export function updateSelectedShape(patch: Partial<Stroke>): void {
  const o = findObj(wiz.selected);
  if (!o || !isStrokeType(o.type)) { return; }
  recordUndo();
  Object.assign(o, patch);
  if (isShapeType(o.type)) {
    if (patch.stroke !== undefined) { lastStrokeColor = patch.stroke; }
    if (patch.strokeWidth !== undefined) { lastStrokeWidth = patch.strokeWidth; }
  }
  markDirty();
  rebuildAnno();
  selectById(o.id);
}

const DRAFT = { name: 'anno-draft', listening: false };
const SEE_THROUGH = 'rgba(0,0,0,0.001)';

function draftRect(start: Point, line: Stroke): Draft {
  const node = new Konva.Rect({ x: start.x, y: start.y, width: 1, height: 1, fill: SEE_THROUGH, ...line, ...DRAFT });
  return {
    node,
    stretch: function (p) {
      node.setAttrs({
        x: Math.min(start.x, p.x), y: Math.min(start.y, p.y),
        width: Math.max(1, Math.abs(p.x - start.x)), height: Math.max(1, Math.abs(p.y - start.y))
      });
    }
  };
}

function draftEllipse(start: Point, line: Stroke): Draft {
  const node = new Konva.Ellipse({ x: start.x, y: start.y, radiusX: 1, radiusY: 1, fill: SEE_THROUGH, ...line, ...DRAFT });
  return {
    node,
    stretch: function (p) {
      const w = Math.abs(p.x - start.x), h = Math.abs(p.y - start.y);
      node.setAttrs({
        x: Math.min(start.x, p.x) + w / 2, y: Math.min(start.y, p.y) + h / 2,
        radiusX: Math.max(1, w / 2), radiusY: Math.max(1, h / 2)
      });
    }
  };
}

function draftLine(mode: LineObject['type'], start: Point, line: Stroke): Draft {
  const points = [start.x, start.y, start.x, start.y];
  const node = mode === 'arrow'
    ? new Konva.Arrow({ points: points, ...line, fill: line.stroke, pointerLength: 12, pointerWidth: 12, ...DRAFT })
    : new Konva.Line({ points: points, ...line, lineCap: 'round', ...DRAFT });
  return { node, stretch: function (p) { node.points([start.x, start.y, p.x, p.y]); } };
}

function draftOf(mode: ShapeMode, start: Point): Draft {
  const line = { stroke: lastStrokeColor, strokeWidth: lastStrokeWidth };
  if (mode === 'rect') { return draftRect(start, line); }
  return mode === 'ellipse' ? draftEllipse(start, line) : draftLine(mode, start, line);
}

/** 누른 자리에서 그리기 시작한다. 그림 판 밖에서 놓아도 끝나도록 창에서 듣는다. */
export function startDrawShape(e: Konva.KonvaEvent): void {
  const mode = annoMode;
  if (!isShapeType(mode)) { return; }
  const start = pointerLogical(e.evt as MouseEvent);
  const draft = draftOf(mode, start);
  konvaLayer!.add(draft.node);
  transformer!.moveToTop();
  shapeDrawActive = true;

  const endAt = function (at: MouseEvent): Point { return constrainShapeEnd(mode, start, pointerLogical(at), at.shiftKey); };
  function move(at: MouseEvent): void {
    draft.stretch(endAt(at));
    konvaLayer!.batchDraw();
  }
  const up = function (at: MouseEvent): void {
    window.removeEventListener('mousemove', move, true);
    window.removeEventListener('mouseup', up, true);
    shapeDrawActive = false;
    draft.node.destroy();
    finishDrawShape(mode, start, endAt(at));
  };
  window.addEventListener('mousemove', move, true);
  window.addEventListener('mouseup', up, true);
}

/** Shift 를 누르고 그리면 정사각형 · 정원이 되고, 선과 화살표는 45도씩만 돈다.
    끄는 동안 보이는 것과 놓은 뒤의 것이 같도록 둘 다 여기를 거친다. */
function constrainShapeEnd(mode: ShapeMode, start: Point, p: Point, shift: boolean): Point {
  if (!shift) { return p; }
  const dx = p.x - start.x, dy = p.y - start.y;
  if (isBox(mode)) {
    const side = Math.max(Math.abs(dx), Math.abs(dy));
    return { x: start.x + (dx < 0 ? -side : side), y: start.y + (dy < 0 ? -side : side) };
  }
  const len = Math.sqrt(dx * dx + dy * dy);
  const ang = Math.round(Math.atan2(dy, dx) / (Math.PI / 4)) * (Math.PI / 4);
  return { x: start.x + Math.cos(ang) * len, y: start.y + Math.sin(ang) * len };
}

/** 8px 도 끌지 않았으면 잘못 누른 것으로 본다. */
function isTooSmall(mode: ShapeMode, start: Point, end: Point): boolean {
  const w = Math.abs(end.x - start.x), h = Math.abs(end.y - start.y);
  return isBox(mode) ? (w < 8 && h < 8) : Math.sqrt(w * w + h * h) < 8;
}

function shapeObject(mode: ShapeMode, start: Point, end: Point): ShapeObject | LineObject {
  if (isBox(mode)) {
    return {
      id: rid('o-'), type: mode, x: Math.round(Math.min(start.x, end.x)), y: Math.round(Math.min(start.y, end.y)),
      w: Math.round(Math.abs(end.x - start.x)), h: Math.round(Math.abs(end.y - start.y)),
      stroke: lastStrokeColor, strokeWidth: lastStrokeWidth, rotation: 0
    };
  }
  return {
    id: rid('o-'), type: mode,
    points: [Math.round(start.x), Math.round(start.y), Math.round(end.x), Math.round(end.y)],
    stroke: lastStrokeColor, strokeWidth: lastStrokeWidth, rotation: 0
  };
}

/** 그린 도형을 시트에 넣고 고른다. 도구는 고르기로 돌아간다. */
function finishDrawShape(mode: ShapeMode, start: Point, end: Point): void {
  setAnnoMode('select');
  const sheet = currentSheet();
  if (!sheet || isTooSmall(mode, start, end)) { konvaLayer!.batchDraw(); return; }
  recordUndo();
  const o = shapeObject(mode, start, end);
  sheet.objects.push(o);
  markDirty();
  rebuildAnno();
  selectById(o.id);
}
