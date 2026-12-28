/** 손가락 손짓. 두 손가락으로 키우기, 키운 사진 옮기기, 밀어서 넘기기, 두 번 두드려 키우기. */
import { dragTo, draw, followFinger, fromCenter, grab, keepInside, moveSmoothly, pointOf, withinScale, zoomAt, type Point } from './pan-zoom';
import { showNext, showPrevious } from './show';
import { gesture, parts, resetScale, shown } from './state';

/** 이보다 작게 키운 것은 키우지 않은 것으로 본다. */
const BARELY = 1.05;

/** 한 손가락이 닿은 자리와 시각, 마지막 자리 */
const finger = { start: { x: 0, y: 0 }, last: { x: 0, y: 0 }, at: 0 };
/** 마지막으로 두드린 자리와 시각 */
const tapped = { x: 0, y: 0, at: 0 };
/** 두 손가락이 닿았을 때의 거리 · 배율 · 가운데점 · 사진 자리 */
const pinch = { distance: 0, scale: 1, middle: { x: 0, y: 0 }, x: 0, y: 0 };

const isNear = (a: Point, b: Point, within: number): boolean => Math.abs(a.x - b.x) < within && Math.abs(a.y - b.y) < within;

function twoFingers(touches: TouchList): { distance: number; middle: Point } | null {
  const [a, b] = Array.from(touches, pointOf);
  if (!a || !b || touches.length !== 2) return null;
  return { distance: Math.hypot(a.x - b.x, a.y - b.y), middle: fromCenter({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }) };
}

function oneFinger(touches: TouchList): Point | null {
  const [touch] = Array.from(touches);
  return touch && touches.length === 1 ? pointOf(touch) : null;
}

function startPan(at: Point): void {
  gesture.panning = true;
  gesture.swiping = false;
  grab(at);
  followFinger(true);
}

function onStart({ touches }: TouchEvent): void {
  const two = twoFingers(touches);
  if (two) {
    Object.assign(gesture, { pinching: true, panning: false, swiping: false });
    Object.assign(pinch, { ...two, scale: shown.scale, x: shown.x, y: shown.y });
    followFinger(true);
    return;
  }
  const at = oneFinger(touches);
  if (!at) return;
  Object.assign(finger, { start: at, last: at, at: Date.now() });
  if (shown.scale > BARELY) startPan(at);
  else gesture.swiping = true;
}

/** 손가락 밑의 점이 손가락을 따라오게 처음 자리에서 다시 셈한다. 창 안으로 들이는 일은 손을 뗄 때 한 번만 해야 사진이 미끄러지지 않는다. */
function pinchTo({ distance, middle }: { distance: number; middle: Point }): void {
  if (pinch.distance <= 0) return;
  shown.scale = withinScale(pinch.scale * (distance / pinch.distance));
  const ratio = shown.scale / pinch.scale;
  shown.x = middle.x - ratio * (pinch.middle.x - pinch.x);
  shown.y = middle.y - ratio * (pinch.middle.y - pinch.y);
  draw();
}

function onMove(event: TouchEvent): void {
  const two = gesture.pinching && twoFingers(event.touches);
  if (two) {
    event.preventDefault();
    pinchTo(two);
    return;
  }
  const at = oneFinger(event.touches);
  if (!at) return;
  if (gesture.panning) {
    event.preventDefault();
    dragTo(at);
  } else if (!gesture.pinching && shown.scale > BARELY) {
    event.preventDefault();
    startPan(at);
  } else if (gesture.swiping) {
    finger.last = at;
    // 막지 않으면 브라우저가 스크롤로 알고, 넘긴 직후 잠깐 동안 닫기 단추를 눌러도 듣지 않는다.
    if (event.cancelable) event.preventDefault();
  }
}

/** 두 번째 두드림이면 키우거나 되돌리고 true 를 돌려준다. */
function tapTwice({ touches, changedTouches }: TouchEvent): boolean {
  const [touch] = Array.from(changedTouches);
  if (!touch || touches.length > 0 || gesture.pinching) return false;
  const at = pointOf(touch);
  const now = Date.now();
  if (now - finger.at >= 250 || !isNear(at, finger.start, 20)) return false;
  if (now - tapped.at >= 300 || !isNear(at, tapped, 40)) {
    Object.assign(tapped, { ...at, at: now });
    return false;
  }
  tapped.at = 0;
  gesture.panning = false;
  gesture.swiping = false;
  zoomAt(at, shown.scale > BARELY ? 1 : 2.5);
  moveSmoothly('transform 0.22s ease', 240);
  return true;
}

function endPinch(touches: TouchList): void {
  if (touches.length >= 2) return;
  gesture.pinching = false;
  if (shown.scale <= BARELY) {
    resetScale();
    followFinger(false);
    draw();
    return;
  }
  keepInside();
  draw();
  const left = oneFinger(touches);
  if (left) startPan(left);
  else moveSmoothly('transform 0.18s ease', 200);
}

function endSwipe(): void {
  gesture.swiping = false;
  if (shown.scale > BARELY) return;
  const x = finger.last.x - finger.start.x;
  const far = Math.abs(x);
  const slant = Math.abs(finger.last.y - finger.start.y);
  const isLong = far > 56 && far > slant * 1.2;
  const isQuick = Date.now() - finger.at < 250 && far > 30 && far > slant;
  if (!isLong && !isQuick) return;
  if (x < 0) showNext();
  else showPrevious();
}

function onEnd(event: TouchEvent): void {
  if (tapTwice(event)) return;
  if (gesture.pinching) {
    endPinch(event.touches);
  } else if (gesture.panning) {
    if (event.touches.length > 0) return;
    gesture.panning = false;
    followFinger(false);
  } else if (gesture.swiping) {
    endSwipe();
  }
}

/** 전화가 오거나 화면 가장자리를 쓸어 손짓이 끊긴 것이다. 직원이 끝낸 손짓이 아니므로 사진을 넘기지 않는다. */
function onCancel(): void {
  Object.assign(gesture, { swiping: false, panning: false, pinching: false });
  if (shown.scale <= BARELY) {
    resetScale();
    draw();
  }
  followFinger(false);
}

export function listenForTouch(): void {
  const { stage } = parts();
  stage.addEventListener('touchstart', onStart, { passive: true });
  // 브라우저의 확대와 스크롤을 막아야 하므로 passive 로 달지 않는다.
  stage.addEventListener('touchmove', onMove, { passive: false });
  stage.addEventListener('touchend', onEnd, { passive: true });
  stage.addEventListener('touchcancel', onCancel, { passive: true });
}
