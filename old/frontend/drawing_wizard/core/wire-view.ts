/** 화면을 끌어 옮기고 확대하기. */
import { els } from './els';
import { ZOOM_MAX, ZOOM_MIN, setZoom, zoom } from './menus';
import { isDrawingPen } from './pen-draw';
import { clamp } from './rules';
import type { Point } from './types';
import { isTypingIn } from './wire-keys';

/** 움직이기 시작한 때의 손 자리와 화면 자리. */
interface Grab extends Point { left: number; top: number }

function grabAt(x: number, y: number): Grab { return { x: x, y: y, left: els.canvas.scrollLeft, top: els.canvas.scrollTop }; }

/** 손을 따라 내용이 딸려 오게 옮긴다. */
function dragTo(from: Grab, at: { clientX: number; clientY: number }): void {
  els.canvas.scrollLeft = from.left - (at.clientX - from.x);
  els.canvas.scrollTop = from.top - (at.clientY - from.y);
}

/* ---- Space 를 누른 채 끌기 ---- */

let spaceHeld = false;
/** 끄는 중이 아니면 null. */
let pan: Grab | null = null;

function isSpaceKey(e: KeyboardEvent): boolean { return e.code === 'Space' || e.key === ' ' || e.key === 'Spacebar'; }

function onPanMove(e: MouseEvent): void {
  if (!pan) { return; }
  dragTo(pan, e);
  e.preventDefault();
}

function onPanUp(): void {
  if (!pan) { return; }
  pan = null;
  window.removeEventListener('mousemove', onPanMove, true);
  window.removeEventListener('mouseup', onPanUp, true);
  els.canvas.classList.remove('dws-panning');
}

function onPanDown(e: MouseEvent): void {
  if (!spaceHeld) { return; }
  e.preventDefault();   // 글자가 골라지지 않게
  e.stopPropagation();
  pan = grabAt(e.clientX, e.clientY);
  els.canvas.classList.add('dws-panning');
  window.addEventListener('mousemove', onPanMove, true);
  window.addEventListener('mouseup', onPanUp, true);
}

function onSpaceDown(e: KeyboardEvent): void {
  if (!isSpaceKey(e) || isTypingIn(document.activeElement)) { return; }
  spaceHeld = true;
  e.preventDefault();   // 화면이 내려가거나 초점이 있는 단추가 눌리지 않게
  els.canvas.classList.add('dws-pan-ready');
}

function letSpaceGo(): void {
  spaceHeld = false;
  els.canvas.classList.remove('dws-pan-ready');
  onPanUp();
}

/** Space 를 누르고 있는 동안만 끌기가 화면을 옮긴다. 그림 판이 먼저 받으면 그림이 끌리므로 내려가는 길(capture)에서 가로챈다. */
export function wirePan(): void {
  els.canvas.addEventListener('mousedown', onPanDown, true);
  window.addEventListener('keydown', onSpaceDown);
  window.addEventListener('keyup', function (e) { if (isSpaceKey(e)) { letSpaceGo(); } });
  window.addEventListener('blur', letSpaceGo);   // 다른 창으로 가면 뗀 것을 알 수 없다
}

/* ---- 휠 ---- */

/** Alt · Ctrl 을 누른 휠(트랙패드로 벌리기도 이리 온다)은 한 칸에 10%씩 키우고 줄인다. 커서 아래의 자리는 그대로 둔다. */
export function onWheelZoom(e: WheelEvent): void {
  if (!e.altKey && !e.ctrlKey && !e.metaKey) { return; }
  e.preventDefault();
  const rect = els.canvas.getBoundingClientRect();
  const px = e.clientX - rect.left, py = e.clientY - rect.top;
  const x = (els.canvas.scrollLeft + px) / zoom, y = (els.canvas.scrollTop + py) / zoom;   // 배율과 상관없는 도면 자리
  const nz = clamp(zoom + (e.deltaY < 0 ? 0.1 : -0.1), ZOOM_MIN, ZOOM_MAX);
  if (nz === zoom) { return; }
  setZoom(nz);
  els.canvas.scrollLeft = x * nz - px;
  els.canvas.scrollTop = y * nz - py;
}

/* ---- 손가락 ---- */

/** 손가락 하나는 옮기기, 둘은 벌려 키우기. */
type Gesture =
  | { kind: 'pan'; from: Grab }
  | { kind: 'pinch'; dist: number; zoom: number; at: Point };

let gesture: Gesture | null = null;

/** 펜슬을 뺀 손가락들. 펜슬은 그리는 데 쓴다. */
function fingersOf(touches: TouchList): Touch[] {
  return Array.from(touches).filter(function (one: Touch & { touchType?: string }) { return one.touchType !== 'stylus'; });
}

function distance(a: Touch, b: Touch): number {
  const dx = a.clientX - b.clientX, dy = a.clientY - b.clientY;
  return Math.sqrt(dx * dx + dy * dy) || 1;
}

/** 두 손가락 한가운데. 도면 칸의 왼쪽 위에서 잰다. */
function middle(a: Touch, b: Touch): Point {
  const rect = els.canvas.getBoundingClientRect();
  return { x: (a.clientX + b.clientX) / 2 - rect.left, y: (a.clientY + b.clientY) / 2 - rect.top };
}

function beginGesture(a: Touch, b: Touch | undefined): void {
  if (!b) { gesture = { kind: 'pan', from: grabAt(a.clientX, a.clientY) }; return; }
  const m = middle(a, b);
  gesture = {
    kind: 'pinch', dist: distance(a, b), zoom: zoom,
    at: { x: (els.canvas.scrollLeft + m.x) / zoom, y: (els.canvas.scrollTop + m.y) / zoom },
  };
}

function onFingerMove(e: TouchEvent): void {
  if (!gesture) { return; }
  const [a, b] = fingersOf(e.touches);
  if (!a) { return; }
  if ((gesture.kind === 'pinch') !== !!b) { beginGesture(a, b); }   // 손가락 수가 바뀌면 거기서 다시 잰다. 그대로 두면 화면이 튄다
  if (e.cancelable) { e.preventDefault(); }
  e.stopPropagation();
  if (gesture.kind === 'pan') { dragTo(gesture.from, a); return; }
  const now = gesture;
  const nz = clamp(now.zoom * (distance(a, b!) / now.dist), ZOOM_MIN, ZOOM_MAX), m = middle(a, b!);
  setZoom(nz);
  els.canvas.scrollLeft = now.at.x * nz - m.x;
  els.canvas.scrollTop = now.at.y * nz - m.y;
}

function onFingerUp(e: TouchEvent): void {
  const [a, b] = fingersOf(e.touches);
  if (a) { beginGesture(a, b); return; }
  gesture = null;
  window.removeEventListener('touchmove', onFingerMove, true);
  window.removeEventListener('touchend', onFingerUp, true);
  window.removeEventListener('touchcancel', onFingerUp, true);
}

function onFingerDown(e: TouchEvent): void {
  if (isDrawingPen) { return; }   // 펜으로 긋는 동안 손바닥이 닿은 것
  const [a, b] = fingersOf(e.touches);
  if (!a) { return; }
  e.stopPropagation();   // 그림 판이 받으면 그림이 끌린다
  if (e.cancelable) { e.preventDefault(); }
  beginGesture(a, b);
  window.addEventListener('touchmove', onFingerMove, { capture: true, passive: false });
  window.addEventListener('touchend', onFingerUp, true);
  window.addEventListener('touchcancel', onFingerUp, true);
}

/** 태블릿에서 손가락으로 옮기고 키우기. 도면 칸은 브라우저의 손가락 동작을 꺼 두어서 여기서 모두 한다. */
export function wireTouchNav(): void {
  if (!els.canvas) { return; }
  els.canvas.addEventListener('touchstart', onFingerDown, { capture: true, passive: false });
}
