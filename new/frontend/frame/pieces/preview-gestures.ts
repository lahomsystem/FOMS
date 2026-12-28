/** 미리 보기 사진을 휠과 두 손가락으로 확대하고, 확대한 사진을 끌어서 옮긴다. */
import { PINCH_STEP, fingerGap } from './fingers';
import { DRAGGING, applyZoom, isZoomed, scaleBy, zoomOf } from './preview-scale';
import type { DragNote, TapPlace } from './preview-tap';

const WHEEL_STEP = 0.12;
/** 이보다 적게 움직였으면 끈 것이 아니라 누른 것으로 본다. */
const TAP_WOBBLE = 4;

interface Drag {
  id: number;
  x: number;
  y: number;
  tx: number;
  ty: number;
  moved: boolean;
}

export function listenToZoom({ img, stage }: TapPlace): void {
  let lastGap = 0;
  stage.addEventListener('wheel', (event) => {
    if (!img.isConnected) return;
    event.preventDefault();
    scaleBy(img, stage, event.deltaY > 0 ? -WHEEL_STEP : WHEEL_STEP);
  }, { passive: false });
  stage.addEventListener('touchstart', ({ touches }) => {
    lastGap = fingerGap(touches) ?? lastGap;
  }, { passive: true });
  stage.addEventListener('touchmove', (event) => {
    const gap = fingerGap(event.touches);
    if (gap === null || !lastGap) return;
    event.preventDefault();
    scaleBy(img, stage, (gap - lastGap) * PINCH_STEP);
    lastGap = gap;
  }, { passive: false });
  stage.addEventListener('touchend', () => { lastGap = 0; });
}

export function listenToDrag({ img, stage }: TapPlace, note: DragNote): void {
  let drag: Drag | null = null;
  let pointers = 0;

  const letGo = ({ id }: Drag): void => {
    if (stage.hasPointerCapture(id)) stage.releasePointerCapture(id);
    img.classList.remove(DRAGGING);
    img.style.transition = '';
    drag = null;
  };
  const onEnd = ({ pointerId }: PointerEvent): void => {
    pointers = Math.max(0, pointers - 1);
    if (drag?.id !== pointerId) return;
    if (drag.moved) note.justDragged = true;
    letGo(drag);
  };

  stage.addEventListener('pointerdown', (event) => {
    pointers += 1;
    if (pointers > 1) {
      if (drag) letGo(drag);
      return;
    }
    if ((event.pointerType === 'mouse' && event.button !== 0) || !isZoomed(img)) return;
    const { tx, ty } = zoomOf(img);
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY, tx, ty, moved: false };
    img.classList.add(DRAGGING);
    img.style.transition = 'none';
    stage.setPointerCapture(event.pointerId);
    event.preventDefault();
  });
  stage.addEventListener('pointermove', (event) => {
    if (drag?.id !== event.pointerId || pointers > 1) return;
    const dx = event.clientX - drag.x;
    const dy = event.clientY - drag.y;
    drag.moved ||= Math.abs(dx) > TAP_WOBBLE || Math.abs(dy) > TAP_WOBBLE;
    if (!drag.moved) return;
    Object.assign(zoomOf(img), { tx: drag.tx + dx, ty: drag.ty + dy });
    applyZoom(img, stage);
    event.preventDefault();
  });
  stage.addEventListener('pointerup', onEnd);
  stage.addEventListener('pointercancel', onEnd);
}
