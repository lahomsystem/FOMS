// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 그림 다듬기 — image-smooth. */

const UA = (window.navigator && window.navigator.userAgent) || '';
export const enabled = /(Chrome|Chromium|Edg)\//.test(UA) && !/(CriOS|EdgiOS|FxiOS)\//.test(UA);
export const STEP = 2; // 원본이 그릴 크기의 이 배 넘게 크면 사다리에서 고른다

function sizeOf(src) { return { w: src.naturalWidth || src.width || 0, h: src.naturalHeight || src.height || 0 }; }

/** 그릴 기기 픽셀 폭 needW 이상인 사다리 칸 가운데 가장 작은 것(필요한 칸만 그때 만든다). 첫 칸 = 원본. */
export function levelFor(src, needW) {
  let s = sizeOf(src), lad = src._dwsLadder || (src._dwsLadder = [{ c: src, w: s.w, h: s.h }]), top = lad[lad.length - 1];
  while (top.w / 2 >= needW && top.w >= 4 && top.h >= 4) {
    const cv = document.createElement('canvas'), w = Math.round(top.w / 2), h = Math.round(top.h / 2);
    cv.width = w;
    cv.height = h;
    cv.getContext('2d').drawImage(top.c, 0, 0, w, h);
    top = { c: cv, w: w, h: h };
    lad.push(top);
  }
  for (let i = lad.length - 1; i > 0; i--) { if (lad[i].w >= needW) { return lad[i]; } }
  return lad[0];
}

export function sceneFunc(ctx, shape) {
  let raw = ctx ? ctx._context : null, src = shape && shape.attrs ? shape.attrs.image : null, prev = raw ? raw.imageSmoothingQuality : null, lv = null;
  if (raw && src) {
    const t = raw.getTransform ? raw.getTransform() : null, s = sizeOf(src);
    const sx = t ? Math.sqrt(t.a * t.a + t.b * t.b) : 1, sy = t ? Math.sqrt(t.c * t.c + t.d * t.d) : 1;
    const needW = Math.max(shape.width() * sx, s.h ? shape.height() * sy * s.w / s.h : 0);
    if (needW > 0 && s.w > STEP * needW) { lv = levelFor(src, needW); }
  }
  if (raw && enabled) { raw.imageSmoothingQuality = 'high'; }
  if (lv && lv.c !== src) { shape.attrs.image = lv.c; }
  try {
    window.Konva.Image.prototype._sceneFunc.call(shape, ctx);
  } finally {
    if (lv) { shape.attrs.image = src; }
    if (raw && enabled) { raw.imageSmoothingQuality = prev; }
  }
}
