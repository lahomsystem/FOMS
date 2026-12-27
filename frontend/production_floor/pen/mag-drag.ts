/** 도면 위의 점선 틀을 끌어 칸이 볼 자리를 옮긴다. */
import { type Magnifier, boardPoint, isLocked, moveFrame } from './mag-view';
import * as touch from './touch';

/** 끄는 중이던 요소를 벗어나도 사건을 계속 받는다. 잡지 못해도 쓰기와 끌기는 된다. */
export function grab(node: HTMLElement, id: number): void {
  try {
    node.setPointerCapture(id);
  } catch { /* 이미 떨어진 펜이다. */ }
}

/** 마우스의 다른 단추로 누른 것인지. 펜의 지우개 단추는 쓰는 것으로 친다. */
export const isOtherButton = (event: PointerEvent): boolean => event.button > 0 && !touch.rub(event);

function take(mag: Magnifier, event: PointerEvent): void {
  const { frame, over, inside: { stage } } = mag;
  if (mag.drag || isLocked(mag) || isOtherButton(event)) return;
  const [x, y] = boardPoint(mag, event);
  if (x < frame.x || x > frame.x + frame.w || y < frame.y || y > frame.y + frame.h) return;
  mag.drag = { id: event.pointerId, dx: x - frame.x, dy: y - frame.y };
  mag.holdsFinger = event.pointerType === 'touch';
  event.stopImmediatePropagation();
  grab(stage, event.pointerId);
  over?.frame.classList.add('is-drag');
  // 뒤따라 오는 마우스 사건으로 도면까지 끌리지 않게 한다.
  event.preventDefault();
}

/** 판이 쓰거나 확대하기 전에 먼저 듣는다. */
export function dragFrame(mag: Magnifier, event: PointerEvent): void {
  if (!mag.on || mag.forwarding) return;
  if (event.type === 'pointerdown') { take(mag, event); return; }
  const { drag, frame, over } = mag;
  if (!drag || drag.id !== event.pointerId) return;
  event.stopImmediatePropagation();
  if (event.type === 'pointermove') {
    const [x, y] = boardPoint(mag, event);
    moveFrame(mag, x - drag.dx, y - drag.dy);
    return;
  }
  mag.drag = null;
  mag.lineX = frame.x;
  over?.frame.classList.remove('is-drag');
  mag.onChange?.();
}

export function holdFinger(mag: Magnifier, event: TouchEvent): void {
  if (!mag.holdsFinger) return;
  event.stopImmediatePropagation();
  if ((event.type === 'touchend' || event.type === 'touchcancel') && event.touches.length === 0) mag.holdsFinger = false;
}
