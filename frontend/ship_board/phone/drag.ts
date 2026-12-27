/** 세부 창을 아래로 끌어 닫는다. 창 안을 맨 위까지 올렸을 때만 끌린다. */
import type { Stop } from '../../shell/screen';
import { drawerOf, isCovered, isOpen, phoneOf } from './drawer';

/** 이만큼 끌면 닫는다. */
const CLOSE_PX = 90;
/** 짧게 끌어도 이 빠르기(1ms 에 몇 px)를 넘으면 닫는다. */
const FAST_PX_PER_MS = 0.6;
const FAST_MIN_PX = 40;
const OFFSET = '--ship-ph-drag';

interface Drag {
  phone: HTMLElement;
  panel: HTMLElement;
  x: number;
  y: number;
  startedAt: number;
  distance: number;
  isMoving: boolean;
}

/** 끌 수 있는 자리에서 시작한 손짓이면 그 창을 준다. 입력 칸과 내려 둔 창 안은 브라우저에 맡긴다. */
function draggedPhone(target: EventTarget | null): HTMLElement | null {
  if (!(target instanceof Element)) return null;
  const phone = phoneOf(target.closest('[data-ship-ph-drawer]'));
  if (!isOpen(phone) || isCovered() || target.closest('input, textarea, select')) return null;
  const scroller = target.closest('.ship-ph-sheet__scroll');
  return scroller && scroller.scrollTop > 0 ? null : phone;
}

function startDrag({ touches, target }: TouchEvent): Drag | null {
  const [touch] = touches;
  const phone = touches.length === 1 ? draggedPhone(target) : null;
  const panel = phone && drawerOf(phone);
  if (!touch || !phone || !panel) return null;
  return { phone, panel, x: touch.clientX, y: touch.clientY, startedAt: Date.now(), distance: 0, isMoving: false };
}

/** 아래로 끄는지 가린다. 아직 모르면 기다리고, 위로 올리거나 옆으로 밀면 놓아준다. */
function directionOf(right: number, down: number): 'down' | 'wait' | 'other' {
  if (down >= 8 && right <= down) return 'down';
  return down < -4 || right > 8 ? 'other' : 'wait';
}

function isClosing({ distance, startedAt }: Drag): boolean {
  const speed = distance / Math.max(1, Date.now() - startedAt);
  return distance >= CLOSE_PX || (distance > FAST_MIN_PX && speed > FAST_PX_PER_MS);
}

/** 끌기를 듣고, 듣기를 그만두는 함수를 돌려준다. */
export function listenForDrag(close: (phone: HTMLElement) => void): Stop {
  let drag: Drag | null = null;
  const start = (event: TouchEvent): void => { drag = startDrag(event); };
  const move = (event: TouchEvent): void => {
    const [touch] = event.touches;
    if (!drag || !touch || event.touches.length !== 1) return;
    const down = touch.clientY - drag.y;
    if (!drag.isMoving) {
      const direction = directionOf(Math.abs(touch.clientX - drag.x), down);
      if (direction === 'other') drag = null;
      if (!drag || direction !== 'down') return;
      drag.isMoving = true;
      drag.panel.classList.add('is-dragging');
    }
    drag.distance = Math.max(0, down);
    drag.panel.style.setProperty(OFFSET, `${drag.distance}px`);
    // 창 뒤 화면이 같이 끌리거나 새로 고침되지 않게 한다.
    if (event.cancelable) event.preventDefault();
  };
  const end = (): void => {
    const ended = drag;
    drag = null;
    if (!ended?.isMoving) return;
    ended.panel.classList.remove('is-dragging');
    ended.panel.style.removeProperty(OFFSET);
    if (isClosing(ended)) close(ended.phone);
  };
  return listenToTouches(start, move, end);
}

function listenToTouches(start: (event: TouchEvent) => void, move: (event: TouchEvent) => void, end: () => void): Stop {
  document.addEventListener('touchstart', start, { passive: true });
  document.addEventListener('touchmove', move, { passive: false });
  document.addEventListener('touchend', end, { passive: true });
  document.addEventListener('touchcancel', end, { passive: true });
  return () => {
    document.removeEventListener('touchstart', start);
    document.removeEventListener('touchmove', move);
    document.removeEventListener('touchend', end);
    document.removeEventListener('touchcancel', end);
  };
}
