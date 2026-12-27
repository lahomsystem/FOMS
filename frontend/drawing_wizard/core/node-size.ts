/** 끌거나 크기를 바꾼 노드의 값을 그림에 적기. */
import { markDirty } from './backup';
import { findObj } from './history';
import { positionMiniToolbar } from './mini-toolbar';
import { normalizeRotation } from './rules';
import { konvaLayer } from './stage';
import type { AnnoNode, ImageObject, LineObject, PenObject, ShapeObject, SheetObject, TextObject } from './types';

/** 글의 폭을 손잡이로 바꿨는지. 바꿨으면 그 폭으로 고정하고, 옮기거나 돌리기만 했으면 글에 맞춘 폭을 지킨다. */
let _textResizedByHandle = false;

/** 늘린 배율을 폭과 높이로 바꾼다. 배율로 두면 글씨와 선 굵기까지 늘어난다. 선 · 화살표 · 펜은 `commitNode` 가 점에 적는다. */
export function applyLiveTransform(node: AnnoNode): void {
  const t = node.getAttr('annoType');
  if (t === 'text') {
    if (node.getClassName() === 'Group') { return; }   // 모양이 여럿인 글은 돌리기만 한다
    if (Math.abs(node.scaleX() - 1) > 1e-3) { _textResizedByHandle = true; }
    node.width(Math.max(30, node.width() * node.scaleX()));
    node.scaleX(1); node.scaleY(1);
  } else if (t === 'ellipse') {
    const round = node as Konva.Ellipse;
    round.radiusX(Math.max(4, round.radiusX() * node.scaleX()));
    round.radiusY(Math.max(4, round.radiusY() * node.scaleY()));
    node.scaleX(1); node.scaleY(1);
  } else if (t === 'rect' || t === 'image') {
    node.width(Math.max(8, node.width() * node.scaleX()));
    node.height(Math.max(8, node.height() * node.scaleY()));
    node.scaleX(1); node.scaleY(1);
  }
}

/** 끌거나 크기를 바꾸거나 돌린 결과를 시트에 적는다. */
export function commitNode(node: AnnoNode): void {
  const o = findObj(node.getAttr('objId'));
  if (!o) { return; }
  applyLiveTransform(node);   // 여럿을 함께 바꾸면 배율이 남아 있으니 폭과 높이부터 맞춘다
  writeBack(node, o);
  markDirty();
  konvaLayer!.batchDraw();
  positionMiniToolbar();
}

/** 노드의 종류를 보고 적는다. 종류는 노드를 만들 때 시트의 것에서 옮겨 적은 것이다. */
function writeBack(node: AnnoNode, o: SheetObject): void {
  const t = node.getAttr('annoType');
  if (t === 'text') { writeText(node, o as TextObject); }
  else if (t === 'image' || t === 'rect') { writeBox(node, o as ImageObject | ShapeObject); }
  else if (t === 'ellipse') { writeEllipse(node as Konva.Ellipse, o as ShapeObject); }
  else if (t === 'arrow' || t === 'line' || t === 'pen') { writePoints(node as Konva.Line, o as LineObject | PenObject, t === 'pen'); }
}

function writeText(node: AnnoNode, o: TextObject): void {
  o.x = Math.round(node.x()); o.y = Math.round(node.y());
  o.rotation = normalizeRotation(node.rotation());
  const resizedByHandle = _textResizedByHandle;
  _textResizedByHandle = false;   // 다음에 옮기거나 돌릴 때 또 쓰지 않는다
  if (node.getClassName() === 'Group') {
    o.w = Math.round(node.getAttr('richWidth') || o.w || 220);
  } else if (resizedByHandle) {
    o.autoWidth = false;
    o.w = Math.round(node.width());
    o.h = Math.round(node.height());
  } else {
    o.w = Math.round(node.width());
  }
}

function writeBox(node: AnnoNode, o: ImageObject | ShapeObject): void {
  o.x = Math.round(node.x()); o.y = Math.round(node.y());
  o.w = Math.round(node.width()); o.h = Math.round(node.height());
  o.rotation = normalizeRotation(node.rotation());
}

/** 노드는 가운데를, 시트는 왼쪽 위를 자리로 쓴다. */
function writeEllipse(node: Konva.Ellipse, o: ShapeObject): void {
  const rx = node.radiusX(), ry = node.radiusY();
  o.x = Math.round(node.x() - rx); o.y = Math.round(node.y() - ry);
  o.w = Math.round(rx * 2); o.h = Math.round(ry * 2);
  o.rotation = normalizeRotation(node.rotation());
}

/** 옮기고 돌리고 늘린 것을 점에 모두 적고, 노드의 자리 · 각도 · 배율은 처음으로 돌린다. 선과 화살표는 두 점만 쓴다. */
function writePoints(node: Konva.Line, o: LineObject | PenObject, isPen: boolean): void {
  const moved = node.getAbsoluteTransform(), from = node.points(), to: number[] = [];
  const end = isPen ? from.length : 4;
  for (let i = 0; i + 1 < end; i += 2) {
    const at = moved.point({ x: from[i]!, y: from[i + 1]! });
    to.push(at.x, at.y);
  }
  node.points(to.slice());
  node.position({ x: 0, y: 0 }); node.rotation(0); node.scale({ x: 1, y: 1 });
  o.points = to.map(function (v) { return Math.round(v); });
  o.rotation = 0;
}
