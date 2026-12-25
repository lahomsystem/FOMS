/** 카드를 길게 누르면 고르기를 켠다. 고르는 동안 카드를 누르면 관리 시트를 여는 대신 고르거나 뺀다. */
import { CARD, isSelecting, startWith, toggleCard } from './tablet-gallery-pick';
import { closestOf, isTabletLandscape } from './tablet-gallery-screen';

const LONG_PRESS_MS = 500;
/** 손가락이 이보다 많이 움직이면 화면을 넘기는 것으로 본다. */
const MOVE_CANCEL_PX = 10;

interface Press {
  x: number;
  y: number;
  timer: number;
}

let press: Press | null = null;
/** 길게 누른 손을 떼면 누름이 한 번 더 온다. 그 누름이 방금 고른 카드를 도로 빼지 않게 한 번 버린다. */
let dropsNextClick = false;

function clearPress(): void {
  if (press) window.clearTimeout(press.timer);
  press = null;
}

export function resetPress(): void {
  clearPress();
  dropsNextClick = false;
}

function onLongPress(card: Element): void {
  press = null;
  startWith(card);
  dropsNextClick = true;
}

function onPointerDown(e: PointerEvent): void {
  dropsNextClick = false;
  if (!isTabletLandscape()) return;
  if (e.pointerType === 'mouse' && e.button !== 0) return;
  const card = closestOf(e, CARD);
  if (!card) return;
  clearPress();
  press = { x: e.clientX, y: e.clientY, timer: window.setTimeout(() => onLongPress(card), LONG_PRESS_MS) };
}

function onPointerMove(e: PointerEvent): void {
  if (!press) return;
  if (Math.abs(e.clientX - press.x) > MOVE_CANCEL_PX || Math.abs(e.clientY - press.y) > MOVE_CANCEL_PX) clearPress();
}

function onClick(e: MouseEvent): void {
  if (!isTabletLandscape()) return;
  const card = closestOf(e, CARD);
  if (!card || (!dropsNextClick && !isSelecting())) return;
  e.preventDefault();
  e.stopPropagation();
  if (dropsNextClick) dropsNextClick = false;
  else toggleCard(card);
}

/** 카드가 링크라서 길게 누르면 브라우저 메뉴가 뜬다. */
function onContextMenu(e: MouseEvent): void {
  if (isTabletLandscape() && closestOf(e, CARD)) e.preventDefault();
}

/** 관리 시트를 여는 스크립트보다 먼저 알아야 막을 수 있으므로 내려가는 길에서 듣는다. */
export function bindPress(): void {
  document.addEventListener('pointerdown', onPointerDown, true);
  document.addEventListener('pointermove', onPointerMove, true);
  document.addEventListener('pointerup', clearPress, true);
  document.addEventListener('pointercancel', clearPress, true);
  document.addEventListener('click', onClick, true);
  document.addEventListener('contextmenu', onContextMenu);
}
