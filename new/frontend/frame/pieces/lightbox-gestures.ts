/** 넘겨 보기 창의 손짓. 휠 · 두 손가락으로 확대하고, 끌어서 옮기고, 밀어서 넘긴다. */
import { PINCH_STEP, fingerGap } from './fingers';
import { isZoomed, moveTo, scaleBy, toggleDoubleSize, type View } from './lightbox-view';

const WHEEL_STEP = 0.1;
const SWIPE_DISTANCE = 48;

type Spot = Pick<Touch, 'clientX' | 'clientY'>;
type IsClosed = () => boolean;

interface Drag {
  start(at: Spot | undefined): boolean;
  /** 끌고 있지 않으면 아무 일도 하지 않고 false 를 돌려준다. */
  move(at: Spot | undefined): boolean;
  stop(): void;
}

/** 확대한 사진만 끌 수 있다. */
function makeDrag(view: View): Drag {
  let from: { x: number; y: number; tx: number; ty: number } | null = null;
  return {
    start(at) {
      from = at && isZoomed(view) ? { x: at.clientX, y: at.clientY, tx: view.tx, ty: view.ty } : null;
      return from !== null;
    },
    move(at) {
      if (!from || !at) return false;
      moveTo(view, from.tx + (at.clientX - from.x), from.ty + (at.clientY - from.y));
      return true;
    },
    stop() { from = null; },
  };
}

function listenToFingers(view: View, drag: Drag, isClosed: IsClosed): void {
  const { stage } = view;
  let lastGap = 0;

  stage.addEventListener('touchstart', ({ touches }) => {
    const gap = fingerGap(touches);
    if (gap !== null) {
      view.pinched = true;
      drag.stop();
      lastGap = gap;
    } else if (touches.length === 1) drag.start(touches[0]);
  }, { passive: true });

  stage.addEventListener('touchmove', (event) => {
    if (isClosed()) return;
    const { touches } = event;
    if (touches.length === 1 && drag.move(touches[0])) event.preventDefault();
    const gap = fingerGap(touches);
    if (gap === null) return;
    if (lastGap) scaleBy(view, (gap - lastGap) * PINCH_STEP);
    lastGap = gap;
    event.preventDefault();
  }, { passive: false });

  stage.addEventListener('touchend', ({ touches }) => {
    // 두 손가락 중 하나만 떼면 남은 손가락으로 이어서 끈다.
    if (touches.length === 1) drag.start(touches[0]);
    if (touches.length) return;
    lastGap = 0;
    drag.stop();
  }, { passive: true });
}

function listenToMouse(view: View, drag: Drag, isClosed: IsClosed): void {
  const { stage } = view;
  stage.addEventListener('wheel', (event) => {
    if (isClosed()) return;
    event.preventDefault();
    scaleBy(view, event.deltaY > 0 ? -WHEEL_STEP : WHEEL_STEP);
  }, { passive: false });
  stage.addEventListener('mousedown', (event) => {
    if (event.button === 0 && drag.start(event)) event.preventDefault();
  });
  // 사진 밖까지 끌어도 따라오도록 창 전체에서 듣는다.
  window.addEventListener('mousemove', (event) => { if (!isClosed()) drag.move(event); });
  window.addEventListener('mouseup', () => drag.stop());
  stage.addEventListener('dblclick', () => toggleDoubleSize(view));
}

export function enableZoom(view: View, isClosed: IsClosed): void {
  const drag = makeDrag(view);
  listenToFingers(view, drag, isClosed);
  listenToMouse(view, drag, isClosed);
}

/** 한 손가락으로 옆으로 밀면 넘긴다. 확대했거나 두 손가락을 댄 손짓이면 넘기지 않는다. */
export function enableSwipe(view: View, turn: (step: 1 | -1) => void): void {
  let startX = 0;
  view.stage.addEventListener('touchstart', ({ touches }) => {
    const [finger] = Array.from(touches);
    if (touches.length !== 1 || !finger) return;
    startX = finger.clientX;
    view.pinched = false;
  }, { passive: true });
  view.stage.addEventListener('touchend', ({ touches, changedTouches }) => {
    const [finger] = Array.from(changedTouches);
    if (!finger || touches.length || isZoomed(view) || view.pinched) return;
    const moved = finger.clientX - startX;
    if (Math.abs(moved) >= SWIPE_DISTANCE) turn(moved < 0 ? 1 : -1);
  }, { passive: true });
}
