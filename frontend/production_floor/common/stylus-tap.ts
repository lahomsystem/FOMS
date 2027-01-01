/**
 * 펜으로 찍으면 브라우저의 click 을 기다리지 않고 뗀 때 바로 단추를 누른다. 마우스는 브라우저에 맡기고, 손가락은 `finger-tap` 이 맡는다.
 * 안드로이드 크롬은 펜 끝이 조금 떨리거나 0.5초 넘게 대고 있으면 click 을 내지 않고, 단추 사이 틈에 떨어지면 아무것도 누르지 않는다.
 */

import { ask } from '../../shell/hub';
import { fingerCancel, fingerDown, fingerMove, fingerUp, heldBy } from './finger-tap';
import { aimAt, type Aim, buttonOf, canScroll, distanceTo, HOLD, isLocked, isOffLimits, MOVE, NEAR, nearest, SNAP } from './stylus-tap-hit';
import { count, isCounting, offerTapStat, TAP_STAT, timeNextPaint } from './stylus-tap-stat';

/** 눌렀다고 보는 필압. 펜을 드는 동안에도 0.01 쯤이 온다. */
const FIRM = 0.04;
/** 누른 뒤 이 시간(ms) 안에 오는 브라우저의 click 을 한 번 막는다. */
const GUARD = 800;

/** 지금 대고 있는 펜. */
interface Touching extends Aim {
  id: number;
  x: number;
  y: number;
  since: number;
  /** 처음 자리에서 가장 멀리 간 거리. */
  farthest: number;
  /** 브라우저가 끌기로 가져갔다. 뗀 자리는 touchend 로 안다. */
  cancelled: boolean;
  /** 필압이 온 적이 있다. 필압을 늘 0 으로 주는 기기는 뗐다는 알림만 본다. */
  felt: boolean;
  firm: boolean;
  /** 눌려 있던 마지막 자리. */
  last: [x: number, y: number];
}

let pen: Touching | null = null;
let guard: (Aim & { x: number; y: number; finger: boolean; until: number }) | null = null;
let pressing = false;

const showPressed = (button: HTMLElement, on: boolean): void => { button.classList.toggle('is-pen-down', on); };

function letGo(): void {
  if (pen) showPressed(pen.button, false);
  pen = null;
}

const dropGuard = (): void => { guard = null; };

function onDown(event: PointerEvent): void {
  if (event.pointerType === 'touch') {
    // 새 손가락 누름이면 앞 손가락 누름에 뒤따라온 click 은 이미 지나갔다([닫기] 뒤 같은 자리 카드).
    if (guard?.finger) dropGuard();
    fingerDown(event, pen !== null);
  }
  // 펜을 쥔 손바닥은 touch 로 함께 올 수 있어 마우스와 펜만 막기를 푼다.
  if (event.pointerType !== 'mouse' && event.pointerType !== 'pen') return;
  dropGuard();
  if (event.pointerType === 'mouse') return;
  letGo();
  if (event.button > 0 || !event.isPrimary) return;
  if (!event.defaultPrevented) touch(event);
  else if (isCounting() && nearest(event.clientX, event.clientY, SNAP)) count('stage');
}

function touch({ target, pointerId, clientX: x, clientY: y, pressure }: PointerEvent): void {
  if (isOffLimits(target)) return;
  const aim = aimAt(target, x, y);
  if (!aim) {
    if (isCounting() && nearest(x, y, SNAP * 2)) count('tries', 'gap');
    return;
  }
  count('tries');
  pen = { ...aim, id: pointerId, x, y, since: performance.now(), farthest: 0, cancelled: false, felt: pressure > 0, firm: pressure >= FIRM, last: [x, y] };
  showPressed(aim.button, true);
}

/** 펜이 뜬 채로 누름이 먼저 왔다. 진짜로 눌린 자리에서 단추를 다시 잡고, 없으면 처음 단추를 그대로 둔다. */
function aimAgain(held: Touching, x: number, y: number): void {
  const aim = aimAt(document.elementFromPoint(x, y), x, y);
  if (aim && aim.button !== held.button) {
    showPressed(held.button, false);
    showPressed(aim.button, true);
    Object.assign(held, aim);
  }
  Object.assign(held, { x, y, farthest: 0, firm: true });
}

/** 필압으로 보아 펜을 뗐으면 뗀 자리를 준다. 뗐다는 알림이 늦게 오는 기기가 있다. */
function liftedAt(held: Touching, { pressure, clientX, clientY }: PointerEvent): [x: number, y: number] | null {
  if (pressure > 0) return held.firm && pressure < FIRM ? held.last : null;
  return held.felt ? [clientX, clientY] : null;
}

function onMove(event: PointerEvent): void {
  fingerMove(event);
  if (!pen || event.pointerId !== pen.id) return;
  const { clientX: x, clientY: y, pressure } = event;
  if (!pen.cancelled) {
    if (pressure >= FIRM && !pen.firm) aimAgain(pen, x, y);
    const lifted = liftedAt(pen, event);
    if (lifted) {
      count('early');
      finish(pen, ...lifted);
      return;
    }
  }
  pen.farthest = Math.max(pen.farthest, Math.hypot(x - pen.x, y - pen.y));
  if (pressure >= FIRM || !pen.firm) pen.last = [x, y];
  if (pressure > 0) pen.felt = true;
}

/** 찍기가 아니면 그 까닭을 준다. */
function whyNot({ button, snapped, since, farthest, ...from }: Touching, x: number, y: number): 'long' | 'move' | 'out' | null {
  if (performance.now() - since > HOLD) return 'long';
  if (Math.max(farthest, Math.hypot(x - from.x, y - from.y)) > MOVE) return 'move';
  const reach = NEAR + (snapped ? SNAP : 0);
  return !button.isConnected || isLocked(button) || distanceTo(button, x, y) > reach ? 'out' : null;
}

/** 단추를 바로 누르고, 뒤따라 올 브라우저의 click 을 막을 준비를 한다. */
function hit(aim: Aim, x: number, y: number, finger: boolean): void {
  guard = { ...aim, x, y, finger, until: performance.now() + GUARD };
  pressing = true;
  try {
    aim.button.click();
  } finally {
    pressing = false;
  }
}

function finish(held: Touching, x: number, y: number): void {
  letGo();
  const why = whyNot(held, x, y);
  if (why) {
    count(why);
    return;
  }
  const pressedAt = performance.now();
  hit({ button: held.button, snapped: held.snapped }, x, y, false);
  count('hits');
  timeNextPaint(pressedAt);
}

function onUp(event: PointerEvent): void {
  const { pointerId, clientX, clientY } = event;
  const button = event.pointerType === 'touch' ? fingerUp(event) : null;
  if (button) hit({ button, snapped: false }, clientX, clientY, true);
  if (pen && pointerId === pen.id) finish(pen, clientX, clientY);
}

function onCancel({ pointerId }: PointerEvent): void {
  fingerCancel(pointerId);
  if (!pen || pointerId !== pen.id) return;
  pen.cancelled = true;
  showPressed(pen.button, false);
}

/** 끌기를 막는다. 펜을 대고 있어도 손바닥이 낸 touch 는 그대로 둔다. */
function keepFromDragging(event: TouchEvent): void {
  const { touchType } = (event.changedTouches[0] ?? {}) as { touchType?: string };
  if (event.cancelable && (!touchType || touchType === 'stylus')) event.preventDefault();
}

/** 굴러갈 것이 없는 자리는 닿을 때부터 막는다. 뜬 채 온 펜이 크게 흔들려도 찍기가 끊기지 않는다. */
function onTouchStart(event: TouchEvent): void {
  const finger = heldBy(event.target);
  if (finger) {
    if (finger.inWindow && event.cancelable && !canScroll(finger.button)) event.preventDefault();
    return;
  }
  if (pen && !pen.cancelled && !canScroll(pen.button)) keepFromDragging(event);
}

/** 굴러가는 자리는 찍기로 보는 거리까지만 막는다. 닿을 때부터 막으면 목록을 펜으로 굴릴 수 없다. */
function onTouchMove(event: TouchEvent): void {
  if (pen && !pen.cancelled && pen.farthest <= MOVE) keepFromDragging(event);
}

function onTouchEnd({ changedTouches }: TouchEvent): void {
  if (!pen?.cancelled) return;
  const finger = changedTouches[0];
  if (finger) finish(pen, finger.clientX, finger.clientY);
  else letGo();
}

/** 이미 누른 찍기에 뒤따라온 브라우저의 click 을 한 번 막는다. 그냥 두면 두 번 눌린다. */
function onClick(event: MouseEvent): void {
  if (pressing || !guard) return;
  const { button, snapped, x, y, until } = guard;
  if (performance.now() > until) {
    dropGuard();
    return;
  }
  // 틈에서 옆 단추로 옮긴 찍기의 click 은 단추가 아닌 곳에 온다.
  // 누르자마자 그 자리 단추가 바뀌었어도([취소] 자리에 [닫기]) 같은 누름의 click 이다.
  const samePlace = event.isTrusted && event.detail > 0 && Math.abs(event.clientX - x) <= NEAR && Math.abs(event.clientY - y) <= NEAR;
  if (!samePlace && !button.contains(event.target as Node) && !(snapped && !buttonOf(event.target))) return;
  dropGuard();
  count('native');
  event.preventDefault();
  event.stopImmediatePropagation();
}

/** 단추를 펜으로 오래 대도 메뉴나 글 고르기가 나오지 않게 한다. */
function onMenu(event: MouseEvent): void {
  if (pen && !pen.cancelled) event.preventDefault();
}

/**
 * 탭에서 한 번만 돈다. 생산 화면을 떠나도 듣기를 떼지 않아, 같은 탭에서 옮겨 간 출고나 시공 화면의 단추도 펜으로 찍을 수 있다.
 * 먼저 실린 것이 듣고 있는데 또 묶으면 한 번 찍을 때 두 번 눌린다.
 */
export function startStylusTap(): void {
  if (ask(TAP_STAT)) return;
  offerTapStat();
  // 그림 칸이 먼저 가져갔는지 보려고 문서까지 올라온 뒤에 듣는다.
  document.addEventListener('pointerdown', onDown); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  document.addEventListener('pointermove', onMove, { passive: true }); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  document.addEventListener('pointerup', onUp); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  document.addEventListener('pointercancel', onCancel); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  document.addEventListener('touchstart', onTouchStart, { passive: false }); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  document.addEventListener('touchmove', onTouchMove, { passive: false }); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  document.addEventListener('touchend', onTouchEnd, { passive: true }); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  document.addEventListener('contextmenu', onMenu); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  document.addEventListener('keydown', dropGuard); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  window.addEventListener('click', onClick, { capture: true }); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
}
