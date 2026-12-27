// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 그림 조각 — part-textsize. */

export const MAX_SIDE = 800;
const DARK = 140; // 줄이면 가는 획이 옅어진다 — 원본 기준 110 보다 조금 너그럽게

function isInk(r, g, b, a) {
  if (a < 128) { return false; }   // 투명 = 바탕
  return (r + g + b) / 3 < DARK || (r > 150 && g < 90 && b < 90) || (b > 150 && r < 90 && g < 120);
}

/** 줄인 그림 픽셀 → 원본 픽셀 단위 글자 높이(모르면 0). 4방향 연결 덩어리만 센다. */
export function fromPixels(px, w, h, scale) {
  const f = (scale > 0 && scale <= 1) ? scale : 1;
  const n = w * h;
  if (!px || !(n > 0) || px.length < n * 4) { return 0; }
  let ink = new Uint8Array(n), i, j;
  for (i = 0, j = 0; i < n; i++, j += 4) {
    if (isInk(px[j], px[j + 1], px[j + 2], px[j + 3])) { ink[i] = 1; }
  }
  // 원본 기준 숫자 꼴: 높이 8~60, 폭 3~45, 점 15개 이상, 세로 ≥ 가로 × 0.9 — 줄인 비율만큼 줄여 본다
  const hMin = Math.max(2, 8 * f), hMax = 60 * f, wMin = Math.max(1, 3 * f), wMax = 45 * f;
  const nMin = Math.max(3, 15 * f * f);
  const stack = new Int32Array(n), heights = [];
  for (let p = 0; p < n; p++) {
    if (!ink[p]) { continue; }
    ink[p] = 0;
    let sp = 0, cnt = 0, x0 = p % w, x1 = x0, y0 = (p - x0) / w, y1 = y0;
    stack[sp++] = p;
    while (sp) {
      const q = stack[--sp], qx = q % w, qy = (q - qx) / w;
      cnt++;
      if (qx < x0) { x0 = qx; } else if (qx > x1) { x1 = qx; }
      if (qy < y0) { y0 = qy; } else if (qy > y1) { y1 = qy; }
      if (qx > 0 && ink[q - 1]) { ink[q - 1] = 0; stack[sp++] = q - 1; }
      if (qx < w - 1 && ink[q + 1]) { ink[q + 1] = 0; stack[sp++] = q + 1; }
      if (qy > 0 && ink[q - w]) { ink[q - w] = 0; stack[sp++] = q - w; }
      if (qy < h - 1 && ink[q + w]) { ink[q + w] = 0; stack[sp++] = q + w; }
    }
    const bh = y1 - y0 + 1, bw = x1 - x0 + 1;
    if (bh >= hMin && bh <= hMax && bw >= wMin && bw <= wMax && cnt >= nMin && bh >= bw * 0.9) { heights.push(bh); }
  }
  if (heights.length < 3) { return 0; }
  heights.sort(function (a, b) { return a - b; });
  return Math.round(heights[heights.length >> 1] / f * 10) / 10;
}

/** 불러온 그림(<img>·canvas) 한 장 → 글자 높이(원본 픽셀, 모르면 0). 흰 바탕에 그려 투명 PNG 도 같게 읽는다. */
export function fromImage(img) {
  try {
    const nw = img.naturalWidth || img.width, nh = img.naturalHeight || img.height;
    if (!nw || !nh) { return 0; }
    const f = Math.min(1, MAX_SIDE / Math.max(nw, nh));
    const w = Math.max(1, Math.round(nw * f)), h = Math.max(1, Math.round(nh * f));
    const canvas = document.createElement('canvas');
    canvas.width = w; canvas.height = h;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, w, h);
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(img, 0, 0, w, h);
    return fromPixels(ctx.getImageData(0, 0, w, h).data, w, h, w / nw);
  } catch (e) {
    return 0;   // 다른 출처 그림 등 읽지 못하면 모름
  }
}
