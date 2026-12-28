/**
 * 화면을 키워도 그림판이 흐려지지 않게 캔버스 해상도를 배율에 맞춘다. 배율은 CSS 로 늘리는 것이라 캔버스는 처음 해상도 그대로다.
 * 배율을 줄이면 해상도도 내려 메모리를 돌려준다. 좌표와 누른 자리 판정, PNG 내보내기는 바뀌지 않는다.
 */

export const CAP = 3; // 이보다 올리면 캔버스가 메모리를 너무 많이 쓴다
export const WAIT = 150;
const STEP = 4; // 0.25 단위로 올려 잡아, 배율이 조금 바뀔 때마다 캔버스를 새로 만들지 않는다

export interface ZoomSharp {
  /** 배율이 바뀌었다고 알린다. 잠깐 쉬면 해상도를 맞춘다. */
  zoom(z: number): void;
  /** 기다리지 않고 지금 맞춘다. */
  apply(): void;
}

/** 배율에 맞는 해상도. 화면 해상도보다 낮추지는 않는다. */
export function target(zoom: number, dpr: number): number {
  const base = dpr > 0 ? dpr : 1;
  if (!(zoom > 1)) { return base; }
  return Math.max(base, Math.min(CAP, Math.ceil(base * zoom * STEP) / STEP));
}

/** devicePixelRatio 가 바뀌면(모니터 옮김 · 브라우저 확대) 한 번 알리고 새 값으로 다시 건다. */
function watchDpr(cb: () => void): void {
  if (!window.matchMedia) { return; }
  const mq = window.matchMedia('(resolution: ' + (window.devicePixelRatio || 1) + 'dppx)');
  function on(): void {
    if (mq.removeEventListener) { mq.removeEventListener('change', on); } else if (mq.removeListener) { mq.removeListener(on); }
    cb();
    watchDpr(cb);
  }
  if (mq.addEventListener) { mq.addEventListener('change', on); } else if (mq.addListener) { mq.addListener(on); }
}

/** 그림판 하나를 맡아 배율과 화면 해상도가 바뀔 때마다 맞춘다. */
export function attach(stage: Konva.Stage): ZoomSharp {
  let zoom = 1, timer: number | undefined;
  function apply(): void {
    timer = undefined;
    const pr = target(zoom, window.devicePixelRatio);
    if (stage.bufferCanvas && stage.bufferCanvas.getPixelRatio() !== pr) { stage.bufferCanvas.setPixelRatio(pr); }   // 반투명 채움+선 도형용
    stage.getLayers().forEach(function (layer) {
      const cv = layer.getCanvas();
      if (cv.getPixelRatio() === pr) { return; }
      cv.setPixelRatio(pr);
      layer.draw();   // 크기를 바꾸면 캔버스가 비워진다 — 다음 프레임을 기다리지 않고 바로 그려 깜빡이지 않게
    });
  }
  function later(): void { clearTimeout(timer); timer = setTimeout(apply, WAIT); }
  watchDpr(later);
  return { zoom: function (z) { zoom = z; later(); }, apply: apply };
}
