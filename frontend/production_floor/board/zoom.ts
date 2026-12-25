/** 크게 보기의 그림을 손가락과 마우스로 키우고 옮긴다. 키우지 않았을 때 옆으로 미는 것은 장 넘기기가 받는다. */

import { offer } from '../../shell/hub';
import { stopWhenRemoved } from '../../shell/screen';
import { root } from '../lib/home';
import type { Zoom } from '../lib/links';
import { picture } from './viewer-state';
import {
  NEARLY_ONE, type Point, apply, at, backToOne, bigButton, clamp, forgetSize, fromCenter, isPenHand, limit, measure, pressBig, refit, stage,
  toggleAt, usable, zoomTo,
} from './zoom-scale';

type Mode = '' | 'pinch' | 'pan' | 'drag';

let mode: Mode = '';
/** 옮기기를 시작한 손 자리와 그때의 그림 자리. */
let pan = { x: 0, y: 0, tx: 0, ty: 0 };
/** 두 손가락을 댄 때의 벌어진 거리 · 배율 · 가운데 자리 · 그림 자리. */
let pinch = { gap: 0, scale: 1, x: 0, y: 0, tx: 0, ty: 0 };
/** 손가락을 댄 때와 자리. 때가 0 이면 두드리기로 치지 않는다. */
let down = { time: 0, x: 0, y: 0 };
let lastTap = { time: 0, x: 0, y: 0 };

const pointOf = (hand: { clientX: number; clientY: number }): Point => ({ x: hand.clientX, y: hand.clientY });

const isNear = (a: Point, b: Point, px: number): boolean => Math.abs(a.x - b.x) < px && Math.abs(a.y - b.y) < px;

const middle = (a: Touch, b: Touch): Point => ({ x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 });

const gapOf = (a: Touch, b: Touch): number => Math.sqrt((a.clientX - b.clientX) ** 2 + (a.clientY - b.clientY) ** 2);

/** 장을 열거나 넘기거나 닫을 때 처음 크기로 되돌린다. */
function reset(): void {
  backToOne();
  forgetSize();
  mode = '';
  lastTap.time = 0;
  down.time = 0;
  apply(false);
}

function startPan({ x, y }: Point, next: Mode): void {
  mode = next;
  pan = { x, y, tx: at.tx, ty: at.ty };
  stage.classList.remove('is-anim');
}

function panTo({ x, y }: Point): void {
  at.tx = pan.tx + (x - pan.x);
  at.ty = pan.ty + (y - pan.y);
  clamp();
  apply(false);
}

function onTouchStart(event: TouchEvent): void {
  if (!usable(event)) return;
  const [first, second] = Array.from(event.touches);
  if (!first) return;
  measure();
  if (second) {
    mode = 'pinch';
    down.time = 0;
    pinch = { gap: gapOf(first, second), scale: at.scale, ...fromCenter(middle(first, second)), tx: at.tx, ty: at.ty };
    return;
  }
  down = { time: Date.now(), ...pointOf(first) };
  if (at.scale > NEARLY_ONE) startPan(pointOf(first), 'pan');
  else mode = '';
}

/**
 * 손가락 아래에 있던 곳이 손가락을 따라오게 한다.
 * 늘 손을 댄 때의 값에서 셈한다. 움직일 때마다 가장자리를 맞추면 도면이 가운데로 미끄러지므로 손을 뗄 때 한 번 맞춘다.
 */
function pinchTo(a: Touch, b: Touch): void {
  if (pinch.gap <= 0) return;
  const next = limit(pinch.scale * (gapOf(a, b) / pinch.gap));
  const ratio = next / pinch.scale;
  const { x, y } = fromCenter(middle(a, b));
  at.tx = x - ratio * (pinch.x - pinch.tx);
  at.ty = y - ratio * (pinch.y - pinch.ty);
  at.scale = next;
  apply(false);
}

function onTouchMove(event: TouchEvent): void {
  if (!usable(event)) return;
  // 화면 전체가 커지거나 당겨서 새로 고쳐지는 것을 막는다.
  if (event.cancelable) event.preventDefault();
  const [first, second] = Array.from(event.touches);
  if (first && second) {
    if (mode === 'pinch') pinchTo(first, second);
    return;
  }
  if (!first) return;
  if (mode !== 'pan' && at.scale > NEARLY_ONE) startPan(pointOf(first), 'pan');
  if (mode === 'pan') panTo(pointOf(first));
}

/** 짧게 두드렸으면 두드린 자리를 준다. */
function tapPoint(event: TouchEvent): Point | null {
  const hand = event.changedTouches[0];
  if (!hand || event.touches.length || mode === 'pinch') return null;
  if (!down.time || Date.now() - down.time >= 250) return null;
  return isNear(pointOf(hand), down, 20) ? pointOf(hand) : null;
}

/** 같은 곳을 잇달아 두 번 두드렸는지. 아니면 첫 번째 두드림으로 적어 둔다. */
function isSecondTap(tap: Point): boolean {
  const now = Date.now();
  if (now - lastTap.time < 300 && isNear(tap, lastTap, 40)) return true;
  lastTap = { time: now, ...tap };
  return false;
}

function endPinch(left: Touch | undefined): void {
  if (at.scale <= NEARLY_ONE) {
    mode = '';
    backToOne();
    apply(false);
    return;
  }
  clamp();
  apply(!left);
  if (left) startPan(pointOf(left), 'pan');
  else mode = '';
}

function onTouchEnd(event: TouchEvent): void {
  if (!usable(event)) return;
  const tap = tapPoint(event);
  if (tap && isSecondTap(tap)) {
    lastTap.time = 0;
    mode = '';
    // 두 번째 두드림이 누르기나 브라우저 확대로 이어지지 않게 한다.
    if (event.cancelable) event.preventDefault();
    toggleAt(tap);
    return;
  }
  const left = event.touches.length;
  if (mode === 'pinch' && left < 2) endPinch(event.touches[0]);
  else if (left === 0) mode = '';
}

/** 전화가 오거나 뒤로 가기 손짓이 되면 브라우저가 손짓을 가져간다. 키운 것은 그대로 둔다. */
function onTouchCancel(event: TouchEvent): void {
  isPenHand(event);
  mode = '';
  down.time = 0;
  if (at.scale <= NEARLY_ONE) backToOne();
  else clamp();
  apply(false);
}

function onWheel(event: WheelEvent): void {
  if (!usable()) return;
  event.preventDefault();
  zoomTo(at.scale * (event.deltaY > 0 ? 0.9 : 1.1), pointOf(event), false);
}

function onMouseDown(event: MouseEvent): void {
  if (!usable() || event.button) return;
  // 그림이 끌려 나오지 않게 한다.
  event.preventDefault();
  if (at.scale <= 1) return;
  measure();
  startPan(pointOf(event), 'drag');
}

function onMouseMove(event: MouseEvent): void {
  if (mode !== 'drag') return;
  event.preventDefault();
  panTo(pointOf(event));
}

function onMouseUp(): void {
  if (mode === 'drag') mode = '';
}

export function startZoom(): void {
  if (!picture) return;
  stage.addEventListener('touchstart', onTouchStart, { passive: true });
  stage.addEventListener('touchmove', onTouchMove, { passive: false });
  stage.addEventListener('touchend', onTouchEnd, { passive: false });
  stage.addEventListener('touchcancel', onTouchCancel, { passive: true });
  stage.addEventListener('wheel', onWheel, { passive: false });
  stage.addEventListener('mousedown', onMouseDown);
  bigButton?.addEventListener('click', pressBig);
  offer<Zoom>('FomsPartsZoom', { reset, refit, onMouseMove, onMouseUp, state: () => ({ ...at }) }, { forOldScripts: true });
  // 끌다가 그림 밖으로 나가도 따라오게 문서에서 받는다.
  document.addEventListener('mousemove', onMouseMove);
  document.addEventListener('mouseup', onMouseUp);
  window.addEventListener('resize', refit);
  stopWhenRemoved(root, [
    () => document.removeEventListener('mousemove', onMouseMove),
    () => document.removeEventListener('mouseup', onMouseUp),
    () => window.removeEventListener('resize', refit),
  ]);
}
