/** 창을 아래로 쓸어내려 닫는다. */

import { stopWhenRemoved } from '../../shell/screen';
import { CANVAS, findSheet } from './state';

/** 이만큼 내리면 천천히 내려도 닫는다. */
const CLOSE_PX = 90;
/** 이보다 많이, 빠르게(1ms 에 0.6px 넘게) 내리면 짧게 쓸어도 닫는다. */
const FLICK_PX = 40;
const FLICK_SPEED = 0.6;
const SETTLE_MS = 200;
const OFFSET = '--foms-cgate-drag';
const PANEL = '.foms-cgate-sheet__panel';

interface Drag {
  panel: HTMLElement;
  startY: number;
  startedAt: number;
  moved: number;
  /** 창을 끌기 시작했다. 그 전에는 창 안을 움직이려는 손짓일 수 있다. */
  on: boolean;
}

let drag: Drag | null = null;

/** 끌 수 있는 창. 서명을 그리거나 글을 적는 칸에서 시작한 손짓은 건드리지 않는다. */
function panelAt(target: Element): HTMLElement | null {
  const sheet = findSheet();
  if (!sheet || sheet.hidden || !target.closest) return null;
  if (target.closest(`${CANVAS}, textarea, input, select`)) return null;
  const panel = target.closest<HTMLElement>(PANEL);
  return panel && sheet.contains(panel) ? panel : null;
}

/** 창 안을 위로 올려 둔 채 내리면 창이 아니라 창 안이 움직여야 한다. */
function startDrag(event: TouchEvent): void {
  const panel = panelAt(event.target as Element);
  const [finger] = Array.from(event.touches);
  if (!panel || !finger || event.touches.length !== 1 || panel.scrollTop > 0) {
    drag = null;
    return;
  }
  drag = { panel, startY: finger.clientY, startedAt: Date.now(), moved: 0, on: false };
}

function moveDrag(event: TouchEvent): void {
  const [finger] = Array.from(event.touches);
  if (!drag || !finger || event.touches.length !== 1) return;
  const moved = finger.clientY - drag.startY;
  if (!drag.on) {
    if (moved < -4) drag = null;
    if (!drag || moved < 8) return;
    drag.on = true;
    drag.panel.classList.add('is-dragging');
  }
  drag.moved = Math.max(0, moved);
  drag.panel.style.setProperty(OFFSET, `${drag.moved}px`);
  // 창 뒤의 화면이 같이 끌리거나 새로 고침되지 않게 한다.
  if (event.cancelable) event.preventDefault();
}

function settle(panel: HTMLElement): void {
  panel.classList.add('is-settling');
  panel.style.setProperty(OFFSET, '0px');
  setTimeout(() => {
    panel.classList.remove('is-settling');
    panel.style.removeProperty(OFFSET);
  }, SETTLE_MS);
}

function endDrag(close: () => void): void {
  const ended = drag;
  drag = null;
  if (!ended?.on) return;
  const { panel, moved, startedAt } = ended;
  const flicked = moved > FLICK_PX && moved / Math.max(1, Date.now() - startedAt) > FLICK_SPEED;
  panel.classList.remove('is-dragging');
  if (moved >= CLOSE_PX || flicked) close();
  else settle(panel);
}

/** 끄는 손짓은 창이 열린 동안만 듣는다. 늘 걸어 두면 화면을 위아래로 밀 때마다 이 코드를 기다린다. */
export function listenToDrag(): void {
  document.addEventListener('touchmove', moveDrag, { passive: false });
}

export function stopDrag(sheet: HTMLElement): void {
  document.removeEventListener('touchmove', moveDrag);
  drag = null;
  const panel = sheet.querySelector<HTMLElement>(PANEL);
  panel?.classList.remove('is-dragging', 'is-settling');
  panel?.style.removeProperty(OFFSET);
}

export function bindDrag(root: HTMLElement, close: () => void): void {
  const end = (): void => endDrag(close);
  document.addEventListener('touchstart', startDrag, { passive: true });
  document.addEventListener('touchend', end, { passive: true });
  document.addEventListener('touchcancel', end, { passive: true });
  stopWhenRemoved(root, [() => {
    document.removeEventListener('touchstart', startDrag);
    document.removeEventListener('touchmove', moveDrag);
    document.removeEventListener('touchend', end);
    document.removeEventListener('touchcancel', end);
  }]);
}
