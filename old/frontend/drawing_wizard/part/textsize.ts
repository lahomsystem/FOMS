/**
 * 그림 속 치수 글자의 높이를 잰다. 자동 배치가 글자를 읽을 수 있는 크기로 놓으려고 쓴다.
 * 작은 잉크 덩어리 가운데 숫자처럼 세로로 긴 것만 모아 높이의 가운데 값을 쓴다. 세 개가 안 되면 모르는 것으로 본다.
 */
import { readSmall, type Picture } from './pixels';

/** 이어진 잉크 덩어리가 차지한 네모와 점의 수. */
interface Blob { dots: number; x0: number; x1: number; y0: number; y1: number }

export const MAX_SIDE = 800;
const DARK = 140; // 줄이면 가는 획이 옅어진다 — 원본 기준 110 보다 조금 너그럽게

function isInk(r: number, g: number, b: number, a: number): boolean {
  if (a < 128) { return false; }   // 투명 = 바탕
  return (r + g + b) / 3 < DARK || (r > 150 && g < 90 && b < 90) || (b > 150 && r < 90 && g < 120);
}

/** 점마다 잉크면 1. */
function inkMap(px: ArrayLike<number>, n: number): Uint8Array {
  const ink = new Uint8Array(n);
  for (let i = 0, j = 0; i < n; i++, j += 4) {
    if (isInk(px[j]!, px[j + 1]!, px[j + 2]!, px[j + 3]!)) { ink[i] = 1; }
  }
  return ink;
}

/** 점 p 에서 위아래 · 양옆으로 이어진 덩어리. 센 점은 ink 에서 지워 다시 세지 않는다. */
function takeBlob(ink: Uint8Array, stack: Int32Array, p: number, w: number, h: number): Blob {
  const blob = { dots: 0, x0: w, x1: 0, y0: h, y1: 0 };
  let sp = 0;
  function take(q: number): void { if (ink[q]) { ink[q] = 0; stack[sp++] = q; } }
  take(p);
  while (sp) {
    const q = stack[--sp]!, qx = q % w, qy = (q - qx) / w;
    blob.dots++;
    blob.x0 = Math.min(blob.x0, qx); blob.x1 = Math.max(blob.x1, qx);
    blob.y0 = Math.min(blob.y0, qy); blob.y1 = Math.max(blob.y1, qy);
    if (qx > 0) { take(q - 1); }
    if (qx < w - 1) { take(q + 1); }
    if (qy > 0) { take(q - w); }
    if (qy < h - 1) { take(q + w); }
  }
  return blob;
}

/** 숫자처럼 생긴 덩어리인가. 원본에서 높이 8~60, 폭 3~45, 점 15개 이상, 세로 ≥ 가로 × 0.9 이고, f 만큼 줄여서 본다. */
function isDigit(blob: Blob, f: number): boolean {
  const bh = blob.y1 - blob.y0 + 1, bw = blob.x1 - blob.x0 + 1;
  return bh >= Math.max(2, 8 * f) && bh <= 60 * f && bw >= Math.max(1, 3 * f) && bw <= 45 * f &&
    blob.dots >= Math.max(3, 15 * f * f) && bh >= bw * 0.9;
}

/** 줄인 그림 픽셀 → 원본 픽셀 단위 글자 높이(모르면 0). 4방향 연결 덩어리만 센다. */
export function fromPixels(px: ArrayLike<number> | null, w: number, h: number, scale: number): number {
  const f = (scale > 0 && scale <= 1) ? scale : 1;
  const n = w * h;
  if (!px || !(n > 0) || px.length < n * 4) { return 0; }
  const ink = inkMap(px, n), stack = new Int32Array(n), heights: number[] = [];
  for (let p = 0; p < n; p++) {
    if (!ink[p]) { continue; }
    const blob = takeBlob(ink, stack, p, w, h);
    if (isDigit(blob, f)) { heights.push(blob.y1 - blob.y0 + 1); }
  }
  if (heights.length < 3) { return 0; }
  heights.sort(function (a, b) { return a - b; });
  return Math.round(heights[heights.length >> 1]! / f * 10) / 10;
}

/** 불러온 그림(<img>·canvas) 한 장 → 글자 높이(원본 픽셀, 모르면 0). 흰 바탕에 그려 투명 PNG 도 같게 읽는다. */
export function fromImage(img: Picture): number {
  try {
    const small = readSmall(img, MAX_SIDE, true);
    return small ? fromPixels(small.data, small.w, small.h, small.w / small.fullW) : 0;
  } catch {
    return 0;   // 다른 출처 그림 등 읽지 못하면 모름
  }
}
