/** 그림을 작게 그려 점을 읽는다. 빗금 · 잉크 · 글자 크기를 잴 때 함께 쓴다. */

export type Picture = HTMLImageElement | HTMLCanvasElement;

export interface SmallPicture {
  /** 점마다 빨강 · 초록 · 파랑 · 불투명도가 차례로 든다. */
  data: Uint8ClampedArray;
  w: number;
  h: number;
  /** 줄이기 전의 폭. */
  fullW: number;
}

/** 그림의 원래 크기. 아직 불러오지 않은 그림은 0 이다. */
export function sizeOf(img: Picture): { w: number; h: number } {
  if (!('naturalWidth' in img)) { return { w: img.width, h: img.height }; }
  return { w: img.naturalWidth || img.width, h: img.naturalHeight || img.height };
}

/**
 * 긴 쪽이 `maxSide` 를 넘지 않게 줄여 흰 바탕에 그린 뒤 점을 읽는다. 투명한 곳은 흰색이 된다.
 * 아직 불러오지 않은 그림이면 null 이다. 다른 출처의 그림처럼 읽지 못하는 것은 예외가 난다.
 */
export function readSmall(img: Picture, maxSide: number, smooth: boolean): SmallPicture | null {
  const { w: nw, h: nh } = sizeOf(img);
  if (!nw || !nh) { return null; }
  const f = Math.min(1, maxSide / Math.max(nw, nh));
  const w = Math.max(1, Math.round(nw * f)), h = Math.max(1, Math.round(nh * f));
  const canvas = document.createElement('canvas');
  canvas.width = w; canvas.height = h;
  const ctx = canvas.getContext('2d', { willReadFrequently: true })!;
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, w, h);
  if (smooth) {
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
  }
  ctx.drawImage(img, 0, 0, w, h);
  return { data: ctx.getImageData(0, 0, w, h).data, w: w, h: h, fullW: nw };
}
