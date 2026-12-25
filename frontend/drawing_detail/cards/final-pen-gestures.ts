/**
 * 확정 도면 펜 화면의 그림을 그 자리에서 키우고 옮기는 손짓.
 *
 * 두 손가락이나 휠로 키우고, 키운 뒤에는 한 손가락이나 마우스로 끈다. 두 번 두드리면 2.5배와 1배를 오간다.
 * 펜이나 마우스로 쓰는 중이거나 손바닥이 닿은 손짓은 받지 않는다.
 */
import { offer } from '../../shell/hub';
import { apply, clamp, fromCenter, isWriting, measure, NEARLY_ONE, refit, reset, s, toOne, usable, within, zoomTo, type Mode, type Point, type Target } from './final-pen-zoom';

interface Zoom {
  attach(viewer: Element): boolean;
  reset(): void;
  refit(): void;
  state(): { scale: number; tx: number; ty: number };
}

type WithZoom = Window & { FomsPartsZoom?: Partial<Zoom> };

const TAP_ZOOM = 2.5;

/** 듣기를 이미 붙인 그림 칸. */
const listening = new WeakSet<Element>();

const distance = (a: Point, b: Point): number => Math.sqrt((a.clientX - b.clientX) ** 2 + (a.clientY - b.clientY) ** 2);
const middle = (stage: Element, a: Point, b: Point): { x: number; y: number } => (
  fromCenter(stage, (a.clientX + b.clientX) / 2, (a.clientY + b.clientY) / 2));

function startPan({ stage }: Target, { clientX, clientY }: Point, mode: Mode): void {
  s.mode = mode;
  s.pan = { x: clientX, y: clientY, tx: s.tx, ty: s.ty };
  stage.classList.remove('is-anim');
}

function panTo(at: Target, { clientX, clientY }: Point): void {
  s.tx = s.pan.tx + (clientX - s.pan.x);
  s.ty = s.pan.ty + (clientY - s.pan.y);
  clamp(at);
  apply();
}

function onTouchStart(event: TouchEvent): void {
  const at = usable(event);
  const { 0: first, 1: second } = event.touches;
  if (!at || !first) return;
  measure(at);
  if (second) {
    s.mode = 'pinch';
    s.down.at = 0;
    s.pinch = { distance: distance(first, second), scale: s.scale, ...middle(at.stage, first, second), tx: s.tx, ty: s.ty };
    return;
  }
  s.down = { at: Date.now(), x: first.clientX, y: first.clientY };
  if (s.scale > NEARLY_ONE) startPan(at, first, 'pan');
  else s.mode = '';
}

/** 손가락 아래의 점이 손가락을 따라온다. 움직일 때마다 가장자리를 맞추면 도면이 미끄러지므로 손을 뗄 때 한 번만 맞춘다. */
function pinchTo({ stage }: Target, first: Point, second: Point): void {
  const from = s.pinch;
  if (from.distance <= 0) return;
  const next = within(from.scale * (distance(first, second) / from.distance));
  const now = middle(stage, first, second);
  const ratio = next / from.scale;
  s.tx = now.x - ratio * (from.x - from.tx);
  s.ty = now.y - ratio * (from.y - from.ty);
  s.scale = next;
  apply();
}

function onTouchMove(event: TouchEvent): void {
  const at = usable(event);
  if (!at) return;
  // 화면 전체 확대나 당겨서 새로 고침이 함께 움직이지 않게 한다.
  if (event.cancelable) event.preventDefault();
  const { 0: first, 1: second } = event.touches;
  if (first && second) {
    if (s.mode === 'pinch') pinchTo(at, first, second);
    return;
  }
  if (!first) return;
  if (s.mode !== 'pan' && s.scale > NEARLY_ONE) startPan(at, first, 'pan');
  if (s.mode === 'pan') panTo(at, first);
}

const isNear = (from: { x: number; y: number }, { clientX, clientY }: Point, px: number): boolean => (
  Math.abs(clientX - from.x) < px && Math.abs(clientY - from.y) < px);

/** 짧게 한 번 두드리고 손을 다 뗐으면 두드린 자리를 준다. */
function tapOf({ touches, changedTouches: { 0: lifted } }: TouchEvent): Point | null {
  if (!lifted || touches.length || s.mode === 'pinch' || !s.down.at) return null;
  return Date.now() - s.down.at < 250 && isNear(s.down, lifted, 20) ? lifted : null;
}

/** 두 번째 두드림이면 키우거나 되돌리고 true 를 준다. */
function onTap(at: Target, event: TouchEvent, tap: Point): boolean {
  const now = Date.now();
  if (now - s.tap.at >= 300 || !isNear(s.tap, tap, 40)) {
    s.tap = { at: now, x: tap.clientX, y: tap.clientY };
    return false;
  }
  s.tap.at = 0;
  s.mode = '';
  // 뒤따르는 누름과 브라우저의 두 번 두드려 확대하기를 막는다.
  if (event.cancelable) event.preventDefault();
  zoomTo(at, s.scale > NEARLY_ONE ? 1 : TAP_ZOOM, tap, true);
  return true;
}

function endPinch(at: Target, { 0: left, 1: another }: TouchList): void {
  if (another) return;
  s.mode = '';
  if (s.scale <= NEARLY_ONE) {
    toOne();
    apply();
    return;
  }
  clamp(at);
  apply(!left);
  if (left) startPan(at, left, 'pan');
}

function onTouchEnd(event: TouchEvent): void {
  const at = usable(event);
  if (!at) return;
  const tap = tapOf(event);
  if (tap && onTap(at, event, tap)) return;
  if (s.mode === 'pinch') endPinch(at, event.touches);
  else if (!event.touches.length) s.mode = '';
}

/** 전화가 오거나 뒤로 가기 손짓에 밀려 손짓이 끊겼다. 키운 모습은 그대로 둔다. */
function onTouchCancel(event: TouchEvent): void {
  isWriting(event);
  if (!s.at) return;
  s.mode = '';
  s.down.at = 0;
  if (s.scale <= NEARLY_ONE) toOne();
  else clamp(s.at);
  apply();
}

function onWheel(event: WheelEvent): void {
  const at = usable();
  if (!at) return;
  event.preventDefault();
  zoomTo(at, s.scale * (event.deltaY > 0 ? 0.9 : 1.1), event, false);
}

function onMouseDown(event: MouseEvent): void {
  const at = usable();
  if (!at || event.button) return;
  // 브라우저가 그림을 집어 끌지 않게 한다.
  event.preventDefault();
  if (s.scale <= 1) return;
  measure(at);
  startPan(at, event, 'drag');
}

function onMouseMove(event: MouseEvent): void {
  if (s.mode !== 'drag' || !s.at) return;
  event.preventDefault();
  panTo(s.at, event);
}

function onMouseUp(): void {
  if (s.mode === 'drag') s.mode = '';
}

type Listener = (event: never) => void;

const LISTENERS: [name: string, listener: Listener, isPassive: boolean][] = [
  ['touchstart', onTouchStart, true],
  ['touchmove', onTouchMove, false],
  ['touchend', onTouchEnd, false],
  ['touchcancel', onTouchCancel, true],
  ['wheel', onWheel, false],
  ['mousedown', onMouseDown, false],
];

/** 이 펜 화면이 손짓을 받게 한다. 다른 주문의 펜 화면에서 온 손짓은 그때부터 받지 않는다. */
function attach(viewer: Element): boolean {
  const stage = viewer.querySelector<HTMLElement>('[data-pp-v-zoom]');
  const img = stage?.querySelector<HTMLImageElement>('[data-pp-v-img]');
  if (!stage || !img) return false;
  s.at = { viewer, host: viewer.closest<HTMLElement>('[data-dw-final-pen]') ?? viewer as HTMLElement, stage, img };
  if (!listening.has(stage)) {
    listening.add(stage);
    LISTENERS.forEach(([name, listener, passive]) => {
      stage.addEventListener(name, (event) => { if (s.at?.stage === stage) listener(event as never); }, { passive });
    });
  }
  reset();
  return true;
}

/** 이 화면의 확대. 생산 화면을 먼저 본 탭에는 같은 이름으로 생산 확대가 걸려 있고, 그때는 없는 것으로 본다. */
export function penZoom(): Zoom | null {
  const zoom = (window as WithZoom).FomsPartsZoom;
  return zoom?.attach ? zoom as Zoom : null;
}

const state = (): ReturnType<Zoom['state']> => ({ scale: s.scale, tx: s.tx, ty: s.ty });

/** 확대를 켠다. 생산의 돋보기는 `refit` 을, 장 넘기기는 `state` 를 옛 이름으로 찾는다. */
export function startZoom(): void {
  if ((window as WithZoom).FomsPartsZoom) return;
  offer<Zoom>('FomsPartsZoom', { attach, reset, refit, state }, { forOldScripts: true });
  document.addEventListener('mousemove', onMouseMove);
  document.addEventListener('mouseup', onMouseUp);
  window.addEventListener('resize', refit);
}
