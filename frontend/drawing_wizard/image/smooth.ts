/**
 * 크게 줄인 그림을 곱게 그린다. 그대로 두면 브라우저가 거칠게 줄여 치수선이 끊기고 빗금과 숫자가 뭉개진다.
 * 원본을 반씩 줄인 그림을 처음 필요할 때 만들어 두고, 그릴 크기보다 작지 않은 것 가운데 가장 작은 것으로 그린다.
 * 그리는 동안만 바꾸므로 `node.image()` 는 늘 원본이다. 글자 크기와 빗금은 원본에서 잰다.
 */
import { sizeOf, type Picture } from '../part/pixels';

/** 원본이거나 원본을 반씩 줄인 그림. */
export interface Level { c: Picture; w: number; h: number }

const UA = (window.navigator && window.navigator.userAgent) || '';
/** 줄일 때 가장 고운 필터를 쓸 수 있는 브라우저인가. 다른 브라우저는 필터가 없거나 너무 느리다. */
export const enabled = /(Chrome|Chromium|Edg)\//.test(UA) && !/(CriOS|EdgiOS|FxiOS)\//.test(UA);
export const STEP = 2; // 원본이 그릴 크기의 이 배 넘게 크면 줄여 둔 것에서 고른다

/** 원본마다 만들어 둔 그림. 큰 것부터 차례로 있고 첫 칸은 원본이다. */
const ladders = new WeakMap<Picture, Level[]>();

function ladderOf(src: Picture): Level[] {
  const made = ladders.get(src) || [{ c: src, ...sizeOf(src) }];
  ladders.set(src, made);
  return made;
}

/** 그릴 기기 픽셀 폭 needW 이상인 칸 가운데 가장 작은 것(필요한 칸만 그때 만든다). 첫 칸 = 원본. */
export function levelFor(src: Picture, needW: number): Level {
  const lad = ladderOf(src);
  let top = lad[lad.length - 1]!;
  while (top.w / 2 >= needW && top.w >= 4 && top.h >= 4) {
    const cv = document.createElement('canvas'), w = Math.round(top.w / 2), h = Math.round(top.h / 2);
    cv.width = w;
    cv.height = h;
    cv.getContext('2d')!.drawImage(top.c, 0, 0, w, h);
    top = { c: cv, w: w, h: h };
    lad.push(top);
  }
  for (let i = lad.length - 1; i > 0; i--) { if (lad[i]!.w >= needW) { return lad[i]!; } }
  return lad[0]!;
}

/** 지금 그릴 크기에 맞는 그림. 많이 줄이지 않으면 null 이고, 그때는 원본으로 그린다. */
function levelNow(raw: CanvasRenderingContext2D, shape: Konva.Shape, src: Picture): Level | null {
  const t = raw.getTransform ? raw.getTransform() : null, s = sizeOf(src);
  const sx = t ? Math.sqrt(t.a * t.a + t.b * t.b) : 1, sy = t ? Math.sqrt(t.c * t.c + t.d * t.d) : 1;
  const needW = Math.max(shape.width() * sx, s.h ? shape.height() * sy * s.w / s.h : 0);
  return needW > 0 && s.w > STEP * needW ? levelFor(src, needW) : null;
}

/** 그림 노드의 그리기. 그리다 멈춰도 원본과 필터를 되돌려 놓는다. */
export function sceneFunc(ctx: Konva.Context, shape: Konva.Shape): void {
  const raw = ctx._context, src = shape.attrs.image as Picture | undefined, prev = raw.imageSmoothingQuality;
  const lv = src ? levelNow(raw, shape, src) : null;
  if (enabled) { raw.imageSmoothingQuality = 'high'; }
  if (lv) { shape.attrs.image = lv.c; }
  try {
    Konva.Image.prototype._sceneFunc.call(shape, ctx);
  } finally {
    if (lv) { shape.attrs.image = src; }
    if (enabled) { raw.imageSmoothingQuality = prev; }
  }
}
