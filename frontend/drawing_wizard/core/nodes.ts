/** 저장된 그림 · 글 · 도형을 화면에 그릴 노드로 만들기. */
import { sceneFunc } from '../image/smooth';
import { ANNO_FONT, PEN_TENSION } from './config';
import { emitCore } from './core-events';
import { canSave } from './load';
import { isLockedNode } from './object-actions';
import {
  colorOrDefault,
  normalizePenPoints,
  normalizePoints,
  num,
  penOpacityOrNull,
  penWidthOrDefault,
  sizeOrDefault,
  strokeOrDefault,
} from './rules';
import { viewUrl } from './server';
import { konvaLayer, wireNode } from './stage';
import { startEditText } from './text-edit';
import { measureRunWidth, runsToLines } from './text-runs';
import type { AnnoNode, ImageObject, LineObject, PenObject, ShapeObject, SheetObject, TextObject, TextRun } from './types';

/** 시트의 것 하나를 그릴 노드. 모르는 종류면 null 이다. */
export function buildNode(o: SheetObject): AnnoNode | null {
  switch (o.type) {
    case 'text': return buildText(o);
    case 'image': return buildImage(o);
    case 'rect': return buildRect(o);
    case 'ellipse': return buildEllipse(o);
    case 'arrow': return buildArrow(o);
    case 'line': return buildLine(o);
    case 'pen': return buildPen(o);
    default: return null;
  }
}

/** 노드에 시트의 것과 잇는 값을 달고 끌기 · 고르기를 잇는다. */
function tagNode(node: AnnoNode, o: SheetObject): AnnoNode {
  node.setAttr('annoType', o.type);
  node.setAttr('objId', o.id);
  node.setAttr('annoLocked', !!o.locked);   // 잠근 것은 옮기거나 지우지 못하고, 둘러서 고를 때도 빠진다
  wireNode(node);
  return node;
}

/** 글은 보통 내용에 맞춰 폭이 늘고, 적은 줄바꿈에서만 줄이 바뀐다. `autoWidth` 가 false 면 정한 폭에서 줄을 바꾼다. */
function buildText(o: TextObject): AnnoNode {
  if (o.runs && o.runs.length) { return buildRichText(o, o.runs); }
  const fixed = (o.autoWidth === false);
  const cfg: Konva.TextConfig = {
    x: num(o.x), y: num(o.y), text: String(o.text || ''),
    fontSize: sizeOrDefault(o.size), fill: colorOrDefault(o.color), fontFamily: ANNO_FONT,
    fontStyle: o.bold ? 'bold' : 'normal', align: (o.align === 'center') ? 'center' : 'left',
    lineHeight: 1.25, rotation: num(o.rotation), name: 'anno', draggable: canSave
  };
  if (fixed) {
    cfg.width = num(o.w, 220); cfg.wrap = 'word';   // 정한 폭에서 줄을 바꾼다
  } else {
    cfg.wrap = 'none';                              // 폭을 적지 않으면 글에 맞는다
  }
  const node = new Konva.Text(cfg);
  tagNode(node, o);
  if (!fixed) {
    // 그려 본 폭을 시트에도 적는다. 자리를 잡고 저장할 때 쓴다.
    const natural = Math.max(1, Math.round(node.width()));
    if (o.w !== natural) { o.w = natural; }
  }
  node.on('dblclick', function (e) { e.cancelBubble = true; if (canSave && !isLockedNode(node)) { startEditText(node, false, undefined); } });
  return node;
}

/** 글자마다 모양이 다른 글. 조각마다 노드를 만들어 한 묶음에 넣는다. 적은 줄바꿈에서만 줄이 바뀐다. */
function buildRichText(o: TextObject, runs: TextRun[]): AnnoNode {
  const size = sizeOrDefault(o.size);
  const lineHeight = size * 1.25;
  const align = (o.align === 'center') ? 'center' : 'left';
  const lines = runsToLines(runs);
  const lineWidths = lines.map(function (segs) {
    let w = 0;
    segs.forEach(function (s) { w += measureRunWidth(s.t, size, s.b); });
    return w;
  });
  const groupWidth = Math.max.apply(null, lineWidths.concat([1]));
  const group = new Konva.Group({
    x: num(o.x), y: num(o.y), rotation: num(o.rotation), name: 'anno', draggable: canSave
  });
  lines.forEach(function (segs, li) {
    const xOff = (align === 'center') ? (groupWidth - lineWidths[li]!) / 2 : 0;
    let cursorX = xOff;
    segs.forEach(function (s) {
      group.add(new Konva.Text({
        x: cursorX, y: li * lineHeight, text: s.t, fontSize: size,
        fill: colorOrDefault(s.c), fontFamily: ANNO_FONT,
        fontStyle: s.b ? 'bold' : 'normal', lineHeight: 1.25
      }));
      cursorX += measureRunWidth(s.t, size, s.b);
    });
  });
  group.setAttr('richWidth', Math.round(groupWidth));
  if (o.w !== Math.round(groupWidth)) { o.w = Math.round(groupWidth); }   // 글자 상자의 폭도 그린 폭으로 맞춘다. 자재표의 간격이 이 폭을 쓴다
  tagNode(group, o);
  group.on('dblclick', function (e) { e.cancelBubble = true; if (canSave && !isLockedNode(group)) { startEditText(group, false, undefined); } });
  return group;
}

/** 불러온 그림. 뒤집은 것을 만들면 함께 들고 있는다. */
interface LoadedImage extends HTMLImageElement { _dwsFlip?: Record<string, HTMLCanvasElement> }

/** 불러온 그림을 파일 key 마다 모아 둔다. 고칠 때마다 노드를 모두 새로 만드는데, 그림을 다시 불러오면 그때마다 깜빡인다. */
export const _annoImgCache: Record<string, LoadedImage> = {};
let imgLoadTimer: ReturnType<typeof setTimeout> | 0 = 0;

/** 그림이 다 뜨면 한 번 알린다. 치수 글자의 높이처럼 그림이 떠야 잴 수 있는 것을 다시 계산하게 한다. */
function imagesLoaded(): void {
  if (imgLoadTimer) { clearTimeout(imgLoadTimer); }
  imgLoadTimer = setTimeout(function () { imgLoadTimer = 0; emitCore('render', undefined); }, 150);
}

function buildImage(o: ImageObject): AnnoNode {
  const node = new Konva.Image({
    x: num(o.x), y: num(o.y), width: num(o.w, 200), height: num(o.h, 150),
    rotation: num(o.rotation), image: undefined, name: 'anno', draggable: canSave
  });
  node.sceneFunc(sceneFunc);   // 줄여 그려도 곱게 보이게 한다
  tagNode(node, o);
  if (o.key) { showImage(node, o); }
  return node;
}

/** 불러 둔 그림이면 바로 넣고, 아니면 불러온 뒤에 넣는다. 불러오지 못하면 빈 틀로 남는다. */
function showImage(node: Konva.Image, o: ImageObject): void {
  const cached = _annoImgCache[o.key];
  if (cached && cached.complete && cached.naturalWidth) { node.image(flippedImageSource(cached, o)); return; }
  const img: LoadedImage = cached || new Image();
  _annoImgCache[o.key] = img;
  // 같은 그림 둘이 함께 기다릴 수 있으니 저마다 듣는다. onload 에 넣으면 앞의 것이 빈 틀로 남는다.
  img.addEventListener('load', function () { node.image(flippedImageSource(img, o)); konvaLayer!.batchDraw(); imagesLoaded(); }, { once: true });
  if (!img.src) { img.src = viewUrl(o.key); }
}

/** 뒤집은 그림. 노드를 뒤집으면 자리와 크기가 틀어지므로, 뒤집어 그린 판을 만들어 그림 대신 넣는다. */
function flippedImageSource(img: LoadedImage, o: ImageObject): HTMLImageElement | HTMLCanvasElement {
  const cacheKey = (o.flipX ? 'x' : '') + (o.flipY ? 'y' : '');
  if (!cacheKey || !img.naturalWidth) { return img; }
  const made = img._dwsFlip = img._dwsFlip || {};
  return made[cacheKey] || (made[cacheKey] = drawFlipped(img, !!o.flipX, !!o.flipY));
}

function drawFlipped(img: HTMLImageElement, fx: boolean, fy: boolean): HTMLCanvasElement {
  const cv = document.createElement('canvas');
  cv.width = img.naturalWidth; cv.height = img.naturalHeight;
  const ctx = cv.getContext('2d')!;
  ctx.translate(fx ? cv.width : 0, fy ? cv.height : 0);
  ctx.scale(fx ? -1 : 1, fy ? -1 : 1);
  ctx.drawImage(img, 0, 0);
  return cv;
}

/** 네모와 타원에 함께 쓰는 모양. 속이 비어 보여도 안쪽을 눌러 고를 수 있게 거의 안 보이는 색을 채운다. */
function outline(o: ShapeObject): Konva.ShapeConfig {
  return {
    stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth),
    rotation: num(o.rotation), fill: 'rgba(0,0,0,0.001)', hitStrokeWidth: 12,
    name: 'anno', draggable: canSave
  };
}

function buildRect(o: ShapeObject): AnnoNode {
  const node = new Konva.Rect({
    x: num(o.x), y: num(o.y), width: num(o.w, 80), height: num(o.h, 60), ...outline(o)
  });
  return tagNode(node, o);
}

function buildEllipse(o: ShapeObject): AnnoNode {
  const rx = num(o.w, 80) / 2, ry = num(o.h, 60) / 2;
  const node = new Konva.Ellipse({
    x: num(o.x) + rx, y: num(o.y) + ry, radiusX: Math.max(1, rx), radiusY: Math.max(1, ry), ...outline(o)
  });
  return tagNode(node, o);
}

function buildArrow(o: LineObject): AnnoNode {
  const pts = normalizePoints(o.points);
  const node = new Konva.Arrow({
    points: pts, stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth),
    fill: colorOrDefault(o.stroke), pointerLength: 12, pointerWidth: 12,
    rotation: num(o.rotation), hitStrokeWidth: 12, name: 'anno', draggable: canSave
  });
  return tagNode(node, o);
}

function buildLine(o: LineObject): AnnoNode {
  const pts = normalizePoints(o.points);
  const node = new Konva.Line({
    points: pts, stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth),
    lineCap: 'round', lineJoin: 'round', rotation: num(o.rotation), hitStrokeWidth: 12,
    name: 'anno', draggable: canSave
  });
  return tagNode(node, o);
}

/** 손으로 그은 획. 형광펜은 비치게 하고 겹친 곳이 진해지게 섞는다. */
function buildPen(o: PenObject): AnnoNode {
  const pts = normalizePenPoints(o.points);
  const sw = penWidthOrDefault(o.strokeWidth);
  const node = new Konva.Line({
    points: pts, stroke: colorOrDefault(o.stroke), strokeWidth: sw,
    tension: PEN_TENSION, lineCap: 'round', lineJoin: 'round', rotation: num(o.rotation),
    hitStrokeWidth: Math.max(12, sw), name: 'anno', draggable: canSave
  });
  const op = penOpacityOrNull(o.opacity);
  if (op != null) { node.opacity(op); node.globalCompositeOperation('multiply'); }
  return tagNode(node, o);
}
