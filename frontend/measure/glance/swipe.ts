/** 휴대폰 목록을 옆으로 밀면 옆 담당자 탭으로 옮긴다. */
import { goTab } from './tabs';

const SWIPE_MIN = 60;
const SWIPE_RATIO = 1.5;
/** 민 손을 뗄 때 따라오는 누름을 이 시간 동안 무시한다. */
const IGNORE_CLICK_MS = 400;
const NOT_SWIPE = '[data-meas-visit-toggle], .foms-meas-glance__call, a[href^="tel:"], input, select, textarea';

interface Drag {
  x: number;
  y: number;
  sec: Element;
}

let drag: Drag | null = null;
let suppressUntil = 0;

function press(event: PointerEvent): void {
  drag = null;
  suppressUntil = 0;
  if (!event.isPrimary || !(event.target instanceof Element)) return;
  const sec = event.target.closest('[data-meas-glance-list]')?.closest('[data-meas-glance]');
  if (!sec?.querySelector('[data-meas-glance-tabs]') || event.target.closest(NOT_SWIPE)) return;
  drag = { x: event.clientX, y: event.clientY, sec };
}

function release(event: PointerEvent): void {
  const from = drag;
  drag = null;
  if (!from) return;
  const dx = event.clientX - from.x;
  const dy = event.clientY - from.y;
  if (Math.abs(dx) <= SWIPE_MIN || Math.abs(dx) <= Math.abs(dy) * SWIPE_RATIO) return;
  suppressUntil = Date.now() + IGNORE_CLICK_MS;
  goTab(from.sec, dx < 0 ? 1 : -1);
}

function ignoreClick(event: MouseEvent): void {
  if (!suppressUntil || Date.now() > suppressUntil) return;
  suppressUntil = 0;
  if (!(event.target instanceof Element) || !event.target.closest('[data-meas-glance-list]')) return;
  event.preventDefault();
  event.stopPropagation();
}

export function startSwipe(leaving: AbortSignal): void {
  document.addEventListener('pointerdown', press, { signal: leaving });
  document.addEventListener('pointercancel', () => {
    drag = null;
  }, { signal: leaving });
  document.addEventListener('pointerup', release, { signal: leaving });
  // 줄을 여는 쪽보다 먼저 받아야 막을 수 있다.
  document.addEventListener('click', ignoreClick, { capture: true, signal: leaving });
}
