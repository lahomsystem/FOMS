// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 저장된 그림 · 글 · 도형을 화면에 그릴 노드로 만들기. */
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

/* ---- 노드 빌더 ---------------------------------------------------------- */
export function buildNode(o) {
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

function tagNode(node, o) {
  node.setAttr('annoType', o.type);
  node.setAttr('objId', o.id);
  node.setAttr('annoLocked', !!o.locked);   // 잠금 객체: 이동·변형·삭제·러버밴드 선택 제외
  wireNode(node);
  return node;
}

// 텍스트 폭 모드: auto(기본, autoWidth 미지정 또는 true) = 내용에 맞춰 hug(자연폭, 자동
// 줄바꿈 없음·명시 '\n'만 개행). fixed(autoWidth===false) = 지정 폭 word-wrap(높이 자동).
function buildText(o) {
  if (o.runs && o.runs.length) { return buildRichText(o); }
  const fixed = (o.autoWidth === false);
  const cfg = {
    x: num(o.x), y: num(o.y), text: String(o.text || ''),
    fontSize: sizeOrDefault(o.size), fill: colorOrDefault(o.color), fontFamily: ANNO_FONT,
    fontStyle: o.bold ? 'bold' : 'normal', align: (o.align === 'center') ? 'center' : 'left',
    lineHeight: 1.25, rotation: num(o.rotation), name: 'anno', draggable: canSave
  };
  if (fixed) {
    cfg.width = num(o.w, 220); cfg.wrap = 'word';   // 지정 폭에서 word-wrap
  } else {
    cfg.wrap = 'none';                              // auto: width 미지정=자연폭 hug
  }
  const node = new Konva.Text(cfg);
  tagNode(node, o);
  if (!fixed) {
    // auto: 렌더 자연폭을 o.w 에 동기(bbox/직렬화용). 값이 같으면 재대입 skip → 불필요한
    // dirty·재렌더 루프 방지(rebuild 마다 measureText 는 결정적이라 값 안정적).
    const natural = Math.max(1, Math.round(node.width()));
    if (o.w !== natural) { o.w = natural; }
  }
  node.on('dblclick', function (e) { e.cancelBubble = true; if (canSave && !isLockedNode(node)) { startEditText(node, false); } });
  return node;
}

/** 런 텍스트 = Konva.Group + 줄/런별 Text 조각(글자 단위 색상/굵기). wrap 미지원(명시 개행만). */
function buildRichText(o) {
  const size = sizeOrDefault(o.size);
  const lineHeight = size * 1.25;
  const align = (o.align === 'center') ? 'center' : 'left';
  const lines = runsToLines(o.runs);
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
    const xOff = (align === 'center') ? (groupWidth - lineWidths[li]) / 2 : 0;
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
  if (o.w !== Math.round(groupWidth)) { o.w = Math.round(groupWidth); }   // 글자 상자 폭도 그린 폭으로(V2 자재표 간격 — 예전엔 끌어야 맞춰졌다)
  tagNode(group, o);
  group.on('dblclick', function (e) { e.cancelBubble = true; if (canSave && !isLockedNode(group)) { startEditText(group, false); } });
  return group;
}

// 디코드된 이미지 캐시(key→HTMLImageElement). rebuildAnno 는 펜/도형 커밋마다 전 노드를
// 재생성하는데, 캐시 없이 매번 new Image()+async 로드하면 로드 전까지 노드가 빈 프레임이라
// 획마다 이미지가 깜빡인다. 로드 완료분은 캐시에서 동기 재사용해 깜빡임을 제거한다.
export const _annoImgCache = {};
// 그림이 뜨면 V2 를 한 번 다시 그린다 — 치수 글자 높이 · 예전 양식 기준은 그림이 떠야 잰다(첫 계산은 그림 전이라 미리보기 · % 가 열 때마다 달랐다)
let imgLoadTimer = 0;

function imagesLoaded() {
  if (imgLoadTimer) { clearTimeout(imgLoadTimer); }
  imgLoadTimer = setTimeout(function () { imgLoadTimer = 0; emitCore('render'); }, 150);
}

function buildImage(o) {
  const node = new Konva.Image({
    x: num(o.x), y: num(o.y), width: num(o.w, 200), height: num(o.h, 150),
    rotation: num(o.rotation), image: undefined, name: 'anno', draggable: canSave
  });
  if (window.FomsImageSmooth) { node.sceneFunc(window.FomsImageSmooth.sceneFunc); }   // 줄여 그린 그림 고운 필터(image-smooth.js)
  tagNode(node, o);
  if (o.key) {
    const cached = _annoImgCache[o.key];
    if (cached && cached.complete && cached.naturalWidth) {
      node.image(flippedImageSource(cached, o));   // 재빌드 시 동기 반영 → 깜빡임 없음
    } else {
      const img = cached || new Image();
      _annoImgCache[o.key] = img;
      // 같은 그림 둘(Ctrl+J 사본)이 함께 기다릴 수 있다 — onload 를 덮으면 앞 칸이 다음 편집 전까지 빈 틀로 남았다(스테이징 실화면 2026-10-29)
      img.addEventListener('load', function () { node.image(flippedImageSource(img, o)); konvaLayer.batchDraw(); imagesLoaded(); }, { once: true });
      img.onerror = function () { /* 로드 실패 시 빈 프레임 유지 */ };
      if (!img.src) { img.src = viewUrl(o.key); }
    }
  }
  return node;
}

/* 이미지 뒤집기(flipX/flipY) — 원본 이미지를 뒤집어 그린 캔버스를 Konva.Image 소스로 쓴다.
   노드는 scale 1·offset 0 그대로라 위치/bbox 가 변하지 않고, applyLiveTransform/commitNode 의
   scale→치수 정규화가 뒤집기를 지우지 않는다(뒤집기는 state 의 flipX/flipY 가 정본). */
function flippedImageSource(img, o) {
  const fx = !!(o && o.flipX), fy = !!(o && o.flipY);
  if ((!fx && !fy) || !img || !img.naturalWidth) { return img; }
  const cacheKey = (fx ? 'x' : '') + (fy ? 'y' : '');
  img._dwsFlip = img._dwsFlip || {};
  if (img._dwsFlip[cacheKey]) { return img._dwsFlip[cacheKey]; }
  const cv = document.createElement('canvas');
  cv.width = img.naturalWidth; cv.height = img.naturalHeight;
  const ctx = cv.getContext('2d');
  ctx.translate(fx ? cv.width : 0, fy ? cv.height : 0);
  ctx.scale(fx ? -1 : 1, fy ? -1 : 1);
  ctx.drawImage(img, 0, 0);
  img._dwsFlip[cacheKey] = cv;
  return cv;
}

function buildRect(o) {
  const node = new Konva.Rect({
    x: num(o.x), y: num(o.y), width: num(o.w, 80), height: num(o.h, 60),
    stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth),
    rotation: num(o.rotation), fill: 'rgba(0,0,0,0.001)', hitStrokeWidth: 12,
    name: 'anno', draggable: canSave
  });
  return tagNode(node, o);
}

function buildEllipse(o) {
  const rx = num(o.w, 80) / 2, ry = num(o.h, 60) / 2;
  const node = new Konva.Ellipse({
    x: num(o.x) + rx, y: num(o.y) + ry, radiusX: Math.max(1, rx), radiusY: Math.max(1, ry),
    stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth),
    rotation: num(o.rotation), fill: 'rgba(0,0,0,0.001)', hitStrokeWidth: 12,
    name: 'anno', draggable: canSave
  });
  return tagNode(node, o);
}

function buildArrow(o) {
  const pts = normalizePoints(o.points);
  const node = new Konva.Arrow({
    points: pts, stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth),
    fill: colorOrDefault(o.stroke), pointerLength: 12, pointerWidth: 12,
    rotation: num(o.rotation), hitStrokeWidth: 12, name: 'anno', draggable: canSave
  });
  return tagNode(node, o);
}

function buildLine(o) {
  const pts = normalizePoints(o.points);
  const node = new Konva.Line({
    points: pts, stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth),
    lineCap: 'round', lineJoin: 'round', rotation: num(o.rotation), hitStrokeWidth: 12,
    name: 'anno', draggable: canSave
  });
  return tagNode(node, o);
}

/** 프리핸드 펜 획 — 가변 points Konva.Line(tension 곡선). arrow/line 과 동일한 이동/변형 경로.
    optional opacity(형광펜=0.35)면 반투명 + multiply 합성으로 겹침을 자연스럽게 한다. */
function buildPen(o) {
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
