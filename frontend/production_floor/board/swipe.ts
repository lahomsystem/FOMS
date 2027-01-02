/** 크게 보기에서 그날 도면을 옆으로 넘긴다. 손으로 밀기, ◀ ▶ 단추, 화살표 키가 모두 `step` 으로 온다. */

import { offer } from '../../shell/hub';
import { stopWhenRemoved } from '../../shell/screen';
import { pageZoom } from '../../shell/zoom';
import { root } from '../lib/home';
import { type Swipe, board, zoom } from '../lib/links';
import { leaveTo, listOf, sheetsOf } from './swipe-list';
import { headTo, moved, receiveNeighbors, soon, soonAgain, soonOff } from './swipe-picture';
import { isWriting, picture, viewer } from './viewer-state';
import { stage } from './zoom-scale';

/** 이보다 많이 밀면 넘긴다. */
const TURN_PX = 90;
const SLIDE_MS = 150;
/** 이 안에 다시 누르면 미끄러지지 않고 바로 연다. */
const QUICK_MS = 300;
const EASE = 'transform .15s ease-out';

/** 미는 손가락과 처음 댄 자리, 그때부터 움직인 거리. */
let drag: { id: number; x: number; y: number; dx: number; dy: number } | null = null;
/** 미끄러지는 동안만 있다. 떠날 장, 가는 방향, 미는 거리. */
let turning: { card: HTMLElement | null | undefined; direction: number; width: number } | null = null;
let timer = 0;
/** 다 미끄러진 뒤 전환 효과를 지운다. */
let calm = 0;
let pressedAt = 0;
/** 옆으로 민 뒤에 따라오는 누르기를 막는다. 그림이 아닌 파일이 새 창으로 열리지 않게 한다. */
let swallow = false;

const isBig = (): boolean => (zoom()?.state().scale ?? 1) > 1;

const isIdle = (): boolean => !!picture && !viewer?.hidden && !turning && !isWriting();

const isFree = (): boolean => isIdle() && !isBig();

function stopEase(): void {
  window.clearTimeout(calm);
  picture.style.transition = '';
}

/** 전환 효과가 남아 있으면 확대하거나 밀 때 그림이 손가락보다 늦게 따라온다. */
function slide(px: number, smooth: boolean): void {
  window.clearTimeout(calm);
  picture.style.transition = smooth ? EASE : 'none';
  picture.style.transform = px ? `translateX(${px / pageZoom()}px)` : '';
  if (smooth && !px) calm = window.setTimeout(stopEase, SLIDE_MS);
}

function rest(): void {
  stopEase();
  picture.style.transform = '';
}

const at = (): { list: HTMLElement[]; index: number } => board()?.at() ?? { list: [], index: 0 };

/** 그 방향으로 넘길 장이 없는지. */
function isEnd(direction: number): boolean {
  const { list, index } = at();
  return index + direction < 0 || index + direction >= list.length;
}

/** 넘기는 사이에 닫거나 다른 장을 고르거나 쓰기 시작하지 않았는지. */
const canLand = (card: HTMLElement | null | undefined, direction: number): boolean => (
  isIdle() && board()?.current() === card && !isEnd(direction));

/** 넘어가던 장을 연다. `smooth` 면 반대쪽에서 미끄러져 들어온다. */
function land(smooth: boolean): void {
  if (!turning) return;
  const { card, direction, width } = turning;
  window.clearTimeout(timer);
  turning = null;
  if (isBig()) {
    stopEase();
    return;
  }
  rest();
  if (!canLand(card, direction)) return;
  board()?.go(at().index + direction);
  if (!smooth) return;
  slide(direction * width, false);
  void picture.offsetWidth;
  slide(0, true);
}

/** 지금 장을 옆으로 밀어내고, 다 밀리면 다음 장을 들인다. */
function turn(direction: number): void {
  const { width } = stage.getBoundingClientRect();
  slide(-direction * width, true);
  turning = { card: board()?.current(), direction, width };
  timer = window.setTimeout(() => land(true), SLIDE_MS);
}

/** 미끄러지는 사이에 또 눌렀으면 미끄러짐을 멈추고, 이미 가기로 한 장수를 돌려준다. */
function takeTurning(): number {
  if (!turning) return 0;
  const { card, direction } = turning;
  window.clearTimeout(timer);
  turning = null;
  rest();
  return board()?.current() === card ? direction : 0;
}

/** 누른 만큼 넘긴다. 잇달아 누르거나 키운 채로 누르면 미끄러지지 않고 바로 그 장을 연다. */
function step(direction: number): void {
  const quick = !!turning || Date.now() - pressedAt < QUICK_MS;
  const pending = takeTurning();
  if (!isIdle()) return;
  pressedAt = Date.now();
  const { list, index } = at();
  const target = Math.max(0, Math.min(index + pending + direction, list.length - 1));
  if (target === index) {
    if (!isBig()) slide(0, true);
    return;
  }
  headTo(direction);
  if (!quick && !isBig()) {
    turn(direction);
    return;
  }
  if (!isBig()) rest();
  board()?.go(target);
}

function onPointerDown(event: PointerEvent): void {
  swallow = false;
  if (!event.isPrimary) {
    // 두 번째 손가락이 닿으면 확대다.
    if (drag) rest();
    drag = null;
    return;
  }
  if (turning) land(false);
  if (!isFree() || event.button > 0) return;
  drag = { id: event.pointerId, x: event.clientX, y: event.clientY, dx: 0, dy: 0 };
  try {
    stage.setPointerCapture(event.pointerId);
  } catch {
    // 벌써 뗀 손가락이면 잡지 않아도 된다.
  }
}

function onPointerMove(event: PointerEvent): void {
  if (!drag || event.pointerId !== drag.id) return;
  if (!isFree()) {
    drag = null;
    return;
  }
  drag.dx = event.clientX - drag.x;
  drag.dy = event.clientY - drag.y;
  if (Math.abs(drag.dx) > 10) swallow = true;
  // 끝 장은 조금만 끌려 와 더 없다는 것을 알린다.
  slide(isEnd(drag.dx < 0 ? 1 : -1) ? drag.dx / 4 : drag.dx, false);
}

function onPointerUp(event: PointerEvent): void {
  if (!drag || event.pointerId !== drag.id) return;
  const { dx, dy } = drag;
  drag = null;
  if (!isFree()) return;
  if (Math.abs(dx) > TURN_PX && Math.abs(dx) > Math.abs(dy)) step(dx < 0 ? 1 : -1);
  else if (dx) slide(0, true);
}

function onPointerCancel(): void {
  if (!drag) return;
  drag = null;
  if (isFree()) slide(0, true);
}

function onClick(event: MouseEvent): void {
  if (!swallow) return;
  swallow = false;
  event.preventDefault();
  event.stopPropagation();
}

const isTyping = (target: EventTarget | null): boolean => target instanceof Element && /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName);

/** 크게 보기 위에 다른 창이 떠 있는지. */
function isCovered(): boolean {
  const modal = root.querySelector<HTMLElement>('[data-pp-modal]');
  const dialog = root.querySelector<HTMLElement>('[role="dialog"]:not([hidden]):not([data-pp-viewer])');
  return (!!modal && !modal.hidden) || !!dialog?.offsetParent;
}

function onKey(event: KeyboardEvent): void {
  if (!viewer || viewer.hidden || isCovered() || isTyping(event.target)) return;
  event.preventDefault();
  step(event.key === 'ArrowRight' ? 1 : -1);
}

function onArrow(event: KeyboardEvent): void {
  const isArrow = event.key === 'ArrowLeft' || event.key === 'ArrowRight';
  if (isArrow && !event.altKey && !event.ctrlKey && !event.metaKey) onKey(event);
}

function listenToPicture(): void {
  picture.addEventListener('load', () => {
    picture.classList.remove('is-wait');
    soonOff();
    receiveNeighbors();
  });
  picture.addEventListener('error', () => {
    picture.classList.remove('is-wait');
    soonAgain();
  });
  stage.addEventListener('dragstart', (event) => event.preventDefault());
  stage.addEventListener('pointerdown', onPointerDown);
  stage.addEventListener('pointermove', onPointerMove);
  stage.addEventListener('pointerup', onPointerUp);
  stage.addEventListener('pointercancel', onPointerCancel);
  stage.addEventListener('click', onClick, true);
}

/** 도면 판이 있는 화면에서만 시작한다. */
export function startSwipe(): void {
  if (board()?.root !== root) return;
  if (picture) listenToPicture();
  offer<Swipe>('FomsPartsSwipe', { list: listOf, sheets: sheetsOf, leaveTo, moved, soon, step, onKey });
  document.addEventListener('keydown', onArrow);
  stopWhenRemoved(root, [() => document.removeEventListener('keydown', onArrow), () => window.clearTimeout(timer), () => window.clearTimeout(calm)]);
}
