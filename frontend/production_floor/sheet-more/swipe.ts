/**
 * 작업 시트의 큰 도면을 손가락으로 옆으로 밀어 넘긴다. [앞] [다음] 단추를 대신 누르므로 넘어가는 것은 단추와 같다.
 * 도면이 한 장이면 그 단추가 없어 아무 일도 일어나지 않는다.
 */

import { listen, whileShown } from '../common/while-shown';
import { sheetRoot } from '../lib/sheet-root';

/** 이보다 많이 밀면 넘긴다. */
const TURN_PX = 56;
/** 이 시간(ms) 안에 튕기면 조금만 밀어도 넘긴다. */
const FLICK_MS = 250;
const FLICK_PX = 30;
/** 가로로 민 거리가 세로의 이 배수를 넘어야 한다. 화면을 위아래로 굴리는 것과 가른다. */
const SIDEWAYS = 1.2;
/** 밀고 나서 이 시간(ms) 안에 따라오는 누르기는 막는다. */
const SWALLOW_MS = 600;

/** 손가락을 처음 댄 자리와 때. 두 손가락이 닿으면 확대라서 비운다. */
let touch: { x: number; y: number; at: number } | null = null;
let swallowUntil = 0;
/** 이미 맡은 도면 칸. 두 번 맡으면 한 번 밀어 두 장이 넘어간다. */
let stage: HTMLElement | null = null;

const isZoomed = (): boolean => (window.visualViewport?.scale ?? 1) > 1.01;

function onTouchStart({ touches }: TouchEvent): void {
  const finger = touches[0];
  touch = finger && touches.length === 1 ? { x: finger.clientX, y: finger.clientY, at: Date.now() } : null;
}

function onTouchMove({ touches }: TouchEvent): void {
  if (touches.length !== 1) touch = null;
}

/** 넘길 만큼 밀었으면 그 방향의 단추 이름을 준다. */
function turnOf(from: NonNullable<typeof touch>, to: Touch): string | null {
  const dx = to.clientX - from.x;
  const far = Math.abs(dx);
  const least = Date.now() - from.at < FLICK_MS ? FLICK_PX : TURN_PX;
  if (far <= least || far <= Math.abs(to.clientY - from.y) * SIDEWAYS) return null;
  return dx < 0 ? 'data-foms-sheet-dwg-next' : 'data-foms-sheet-dwg-prev';
}

function onTouchEnd(event: TouchEvent): void {
  if (event.touches.length > 0) return;
  const from = touch;
  const finger = event.changedTouches[0];
  touch = null;
  if (!from || !finger || isZoomed()) return;
  const turn = turnOf(from, finger);
  if (!turn) return;
  swallowUntil = Date.now() + SWALLOW_MS;
  // 브라우저가 민 손짓을 누르기로 바꾸지 않게 한다.
  if (event.cancelable) event.preventDefault();
  sheetRoot?.querySelector<HTMLElement>(`[${turn}]`)?.click();
}

function onTouchCancel(): void {
  touch = null;
}

/** 민 뒤에 따라온 누르기가 크게 보기를 열지 않게 칸에서 먼저 막는다. */
function onClick(event: MouseEvent): void {
  if (Date.now() > swallowUntil) return;
  swallowUntil = 0;
  event.preventDefault();
  event.stopPropagation();
}

function takeStage(): void {
  const now = sheetRoot?.querySelector<HTMLElement>('[data-foms-sheet-dwg-open]');
  if (!now || now === stage) return;
  stage = now;
  touch = null;
  swallowUntil = 0;
  now.addEventListener('touchstart', onTouchStart, { passive: true });
  now.addEventListener('touchmove', onTouchMove, { passive: true });
  now.addEventListener('touchend', onTouchEnd, { passive: false });
  now.addEventListener('touchcancel', onTouchCancel, { passive: true });
  now.addEventListener('click', onClick, true);
}

export function startSheetSwipe(): void {
  if (!sheetRoot) return;
  takeStage();
  whileShown(['foms:erp-shell-fragment-swapped', 'foms:main-content-swapped'].map((name) => listen(document, name, takeStage)));
}
