/**
 * 손가락으로 누른 단추를 찾는다. 손바닥이나 다른 손가락이 함께 닿아 있거나, 창 안 단추에서 미끄러지거나, 오래 대면 브라우저가 click 을 내지 않는다.
 * 창(도면 크게 보기 · 확인 창) 안의 단추와 손이 둘 이상 닿은 때만 맡는다. 목록에서 한 손가락은 화면을 굴릴 수 있게 브라우저에 맡긴다.
 */

import { pen as writer } from '../lib/pen-links';
import { buttonOf, distanceTo, HOLD, isLocked, MOVE, NEAR } from './stylus-tap-hit';

const WINDOW = '[data-pp-viewer], [role="dialog"]';
/** 닿은 폭(px)이 이보다 넓으면 손바닥이다. 공장 태블릿은 손끝도 122px 까지 잡힌다. */
const PALM_WIDTH = 130;

interface Finger {
  button: HTMLElement;
  x: number;
  y: number;
  since: number;
  farthest: number;
  inWindow: boolean;
  /** 대고 있는 동안 다른 손도 닿았다. */
  together: boolean;
}

const fingers = new Map<number, Finger>();
/** 손바닥까지 넣어 지금 닿아 있는 손. */
const touching = new Set<number>();

const show = (button: HTMLElement, on: boolean): void => { button.classList.toggle('is-pen-down', on); };

/** 첫 손이 닿으면 새 묶음이다. 앞 묶음의 끝을 못 봤어도 여기서 푼다. */
function startOver(): void {
  for (const { button } of fingers.values()) show(button, false);
  fingers.clear();
  touching.clear();
}

export function fingerDown(event: PointerEvent, penHeld: boolean): void {
  const { pointerId, clientX: x, clientY: y } = event;
  if (event.isPrimary) startOver();
  touching.add(pointerId);
  const together = touching.size > 1;
  if (together) for (const finger of fingers.values()) finger.together = true;
  // 펜이 닿아 있는 동안 온 손은 손날이다.
  if (penHeld || writer()?.inking?.() || event.defaultPrevented || event.width > PALM_WIDTH) return;
  const button = buttonOf(event.target);
  if (!button) return;
  const inWindow = button.closest(WINDOW) !== null;
  fingers.set(pointerId, { button, x, y, since: performance.now(), farthest: 0, inWindow, together });
  show(button, inWindow);
}

export function fingerMove({ pointerId, clientX, clientY }: PointerEvent): void {
  const finger = fingers.get(pointerId);
  if (finger) finger.farthest = Math.max(finger.farthest, Math.hypot(clientX - finger.x, clientY - finger.y));
}

export function fingerCancel(pointerId: number): void {
  const finger = fingers.get(pointerId);
  if (finger) show(finger.button, false);
  fingers.delete(pointerId);
  touching.delete(pointerId);
}

/** 손가락을 뗐다. 바로 눌러야 할 단추면 그 단추를 준다. */
export function fingerUp({ pointerId, clientX: x, clientY: y }: PointerEvent): HTMLElement | null {
  const finger = fingers.get(pointerId);
  fingerCancel(pointerId);
  if (!finger || !(finger.inWindow || finger.together)) return null;
  const { button } = finger;
  const moved = Math.max(finger.farthest, Math.hypot(x - finger.x, y - finger.y));
  const tapped = performance.now() - finger.since <= HOLD && moved <= MOVE;
  return tapped && button.isConnected && !isLocked(button) && distanceTo(button, x, y) <= NEAR ? button : null;
}

/** 이 touch 가 닿은 단추를 누르고 있는 손가락. touch 번호와 `pointerId` 가 달라 단추로 찾는다. */
export function heldBy(target: EventTarget | null): Finger | null {
  for (const finger of fingers.values()) if (target instanceof Node && finger.button.contains(target)) return finger;
  return null;
}
