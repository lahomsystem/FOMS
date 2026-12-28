/** 펜과 마우스를 기록으로 바꾼다. 손가락은 확대와 옮기기에 쓰므로 받지 않는다. */
import * as eraser from './erase';
import { type Desk, MAX_OBJS, full, paint } from './ink-board';
import { tenth } from './ink-draw';
import { discard, remember } from './ink-history';
import { commitText, openText } from './ink-text';
import * as touch from './touch';
import type { Board, Box, Line, Point, Touching } from './types';
import * as white from './white';

/** 한 선에 담는 값의 수. 서버의 한도를 넘기 전에 끊고 새 선으로 잇는다. */
export const MAX_NUMS = 2000;

/** 이보다 짧은 화살표는 버린다. */
const MIN_ARROW = 16;

const within = (value: number, max: number): number => tenth(Math.max(0, Math.min(max, value)));

/** 화면 1px 이 기록 좌표로 얼마인지도 함께 새로 잰다. */
function pointAt(s: Board, svg: SVGSVGElement, event: PointerEvent): Point {
  const box = svg.getBoundingClientRect();
  s.px = s.base.w / (box.width || 1);
  const x = ((event.clientX - box.left) / (box.width || 1)) * s.base.w;
  const y = ((event.clientY - box.top) / (box.height || 1)) * s.base.h;
  return [within(x, s.base.w), within(y, s.base.h)];
}

/** 지우개에 닿은 것을 모두 지운다. 한 번 대고 끄는 동안은 되돌리기 한 번으로 친다. */
function erase(desk: Desk, touching: Touching, svg: SVGSVGElement, event: PointerEvent): void {
  const { s } = desk;
  const box = svg.getBoundingClientRect();
  const scale = s.base.w / (box.width || 1);
  const hit = eraser.at(s.objs, (event.clientX - box.left) * scale, ((event.clientY - box.top) / (box.height || 1)) * s.base.h, s.eraser, scale);
  if (!hit.length) return;
  if (!touching.pushed) {
    remember(s);
    touching.pushed = true;
  }
  hit.forEach((index) => s.objs.splice(index, 1));
  paint(desk);
}

export function startObject(s: Board, [x, y]: Point): Line | Box {
  if (s.tool === 'arrow') return { type: 'arrow', points: [x, y, x, y], stroke: s.color, strokeWidth: s.width };
  return white.start(s, [x, y]) ?? { type: 'pen', points: [x, y], stroke: s.color, strokeWidth: s.width };
}

/** 화면 1px 안쪽으로 움직인 점은 버린다. 점을 넣었으면 true 를 준다. */
export function addPoint(s: Board, touching: Pick<Touching, 'obj'>, [x, y]: Point): boolean {
  let line = touching.obj;
  if (!line || line.type === 'rect') return false;
  const [lastX = 0, lastY = 0] = line.points.slice(-2);
  if (Math.abs(x - lastX) + Math.abs(y - lastY) < s.px) return false;
  if (line.points.length + 2 > MAX_NUMS) {
    if (s.objs.length >= MAX_OBJS) return false;
    line = { ...line, points: [lastX, lastY] };
    touching.obj = line;
    s.objs.push(line);
  }
  line.points.push(x, y);
  return true;
}

/** 쓰기를 시작해도 되는 사건인지. 태블릿 앱이 맡은 펜과, 떠 있기만 한 펜은 받지 않는다. */
function mayStart({ s, watches }: Desk, event: PointerEvent): boolean {
  if (s.dead || !s.enabled || s.active || event.pointerType === 'touch') return false;
  if (event.button > 0 && !touch.rub(event)) return false;
  return !watches.some((watch) => watch.takes?.(event)) && touch.down(event) === 'ok';
}

/** 펜을 붙잡아 두면 판 밖으로 나가도 이어 받는다. 붙잡지 못해도 쓸 수는 있다. */
function capture(stage: HTMLElement, id: number): void {
  try {
    stage.setPointerCapture(id);
  } catch { /* 이미 떨어진 펜이다 */ }
}

function down(desk: Desk, event: PointerEvent): void {
  const { s, opts, live } = desk;
  const { svg } = s;
  if (!svg || !mayStart(desk, event)) return;
  event.preventDefault();
  commitText(desk);
  capture(opts.stage, event.pointerId);
  const at = pointAt(s, svg, event);
  const tool = touch.rub(event) ? 'erase' : s.tool;
  const touching: Touching = { id: event.pointerId, tool, pushed: false, at, x: event.clientX, y: event.clientY };
  s.active = touching;
  if (tool === 'text') return;
  if (tool === 'erase') { erase(desk, touching, svg, event); return; }
  if (full(desk)) { s.active = null; return; }
  remember(s);
  touching.obj = startObject(s, at);
  s.objs.push(touching.obj);
  if (touching.obj.type === 'rect') paint(desk);
  else live.begin(touching);
}

/** 닿았는지 가리는 쪽의 답. 'end' 는 떨어짐, 'start' 는 누름 없이 다시 닿음이다. */
function contactOf({ s, watches }: Desk, event: PointerEvent): string {
  if (s.active?.id !== event.pointerId && watches.some((watch) => watch.takes?.(event))) return 'ok';
  return touch.move(event, s.active);
}

/** 떨어진 것을 놓치거나 누름 없이 닿는 기기가 있어 움직일 때마다 닿았는지 본다. */
function move(desk: Desk, event: PointerEvent): void {
  const { s } = desk;
  const contact = contactOf(desk, event);
  if (contact === 'start') { down(desk, event); return; }
  if (contact === 'end') { finish(desk, event.pointerId, true); return; }
  if (!s.active || !s.svg || s.active.id !== event.pointerId) return;
  event.preventDefault();
  if (s.active.tool === 'erase') erase(desk, s.active, s.svg, event);
  else follow(desk, s.active, s.svg, event);
}

function follow({ s, live }: Desk, touching: Touching, svg: SVGSVGElement, event: PointerEvent): void {
  const object = touching.obj;
  if (!object) return;
  if (object.type === 'rect') { white.drag(object, touching.at, pointAt(s, svg, event), s.lastG); return; }
  if (object.type === 'arrow') {
    object.points.splice(2, 2, ...pointAt(s, svg, event));
  } else {
    const joined = typeof event.getCoalescedEvents === 'function' ? event.getCoalescedEvents() : [];
    (joined.length ? joined : [event]).forEach((each) => addPoint(s, touching, pointAt(s, svg, each)));
  }
  live.move(touching, event);
}

function tooSmall(object: Line | Box): boolean {
  if (object.type === 'rect') return white.small(object);
  const [startX = 0, startY = 0, x = 0, y = 0] = object.points;
  return object.type === 'arrow' && Math.abs(x - startX) + Math.abs(y - startY) < MIN_ARROW;
}

/** 콕 찍기만 했으면 점 하나를 더해 선으로 만든다. */
function finishDot(object: Line | Box): void {
  if (object.type !== 'pen' || object.points.length !== 2) return;
  const [x = 0, y = 0] = object.points;
  object.points.push(tenth(x + 0.5), tenth(y + 0.5));
}

function finish(desk: Desk, id: number, lifted: boolean): void {
  const { s, live } = desk;
  const touching = s.active;
  if (!touching || touching.id !== id) return;
  s.active = null;
  if (touching.tool === 'text') {
    if (lifted) openText(desk, touching);
    return;
  }
  if (touching.obj) {
    finishDot(touching.obj);
    if (tooSmall(touching.obj)) discard(s);
  }
  live.end(touching);
}

/** 판이 펜 사건을 듣게 한다. 돌려주는 함수를 부르면 그만 듣는다. */
export function listenPen(stage: HTMLElement, desk: () => Desk): () => void {
  const pressed = (event: PointerEvent): void => down(desk(), event);
  const moved = (event: PointerEvent): void => move(desk(), event);
  const ended = (event: PointerEvent): void => finish(desk(), event.pointerId, event.type === 'pointerup');
  const heard = [['pointerdown', pressed], ['pointermove', moved], ['pointerup', ended], ['pointercancel', ended], ['lostpointercapture', ended]] as const;
  heard.forEach(([type, listener]) => stage.addEventListener(type, listener));
  return () => heard.forEach(([type, listener]) => stage.removeEventListener(type, listener));
}
