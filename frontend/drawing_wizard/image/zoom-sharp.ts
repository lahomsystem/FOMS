// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 그림 다듬기 — zoom-sharp. */

export const CAP = 3;
export const WAIT = 150;
const STEP = 4;

export function target(zoom, dpr) {
  const base = dpr > 0 ? dpr : 1;
  if (!(zoom > 1)) { return base; }
  return Math.max(base, Math.min(CAP, Math.ceil(base * zoom * STEP) / STEP));
}

/* devicePixelRatio 가 바뀌면(모니터 옮김 · 브라우저 확대) 한 번 알리고 새 값으로 다시 건다. */
function watchDpr(cb) {
  if (!window.matchMedia) { return; }
  const mq = window.matchMedia('(resolution: ' + (window.devicePixelRatio || 1) + 'dppx)');
  function on() {
    if (mq.removeEventListener) { mq.removeEventListener('change', on); } else if (mq.removeListener) { mq.removeListener(on); }
    cb();
    watchDpr(cb);
  }
  if (mq.addEventListener) { mq.addEventListener('change', on); } else if (mq.addListener) { mq.addListener(on); }
}

export function attach(stage) {
  let zoom = 1, timer = null;
  function apply() {
    timer = null;
    const pr = target(zoom, window.devicePixelRatio);
    if (stage.bufferCanvas && stage.bufferCanvas.getPixelRatio() !== pr) { stage.bufferCanvas.setPixelRatio(pr); }   // 반투명 채움+선 도형용
    stage.getLayers().forEach(function (layer) {
      const cv = layer.getCanvas();
      if (cv.getPixelRatio() === pr) { return; }
      cv.setPixelRatio(pr);
      layer.draw();   // 크기를 바꾸면 캔버스가 비워진다 — 다음 프레임을 기다리지 않고 바로 그려 깜빡이지 않게
    });
  }
  function later() { clearTimeout(timer); timer = setTimeout(apply, WAIT); }
  watchDpr(later);
  return { zoom: function (z) { zoom = z; later(); }, apply: apply };
}
