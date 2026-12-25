/** 돋보기 칸에 크게 쓴 것을 도면에 작게 남긴다. 손가락으로는 쓰지 않는다. */
import * as eraser from './erase';
import { tenth } from './ink-draw';
import { grab, isOtherButton } from './mag-drag';
import { afterForward } from './mag-fwd';
import { type Magnifier, boardRect, isLocked } from './mag-view';
import * as touch from './touch';
import { trace } from './trace';
import type { InkObject, Line, Point, Tool, Touching } from './types';

/** 도면으로 넘기는 사건의 펜 번호. 진짜 펜이나 태블릿 앱이 쓰는 번호와 겹치지 않는다. */
const FORWARD_ID = 9002;

/** 크게 쓴 만큼 가늘게 남긴다. 서버는 0.2 부터 0.05 단위로 받는다. */
export const thin = ({ on, zoom }: Magnifier, width: number): number => (on ? Math.max(0.2, Math.round((width / zoom) * 20) / 20) : width);

const within = (value: number, limit: number): number => tenth(Math.max(0, Math.min(limit, value)));

/** 칸의 1px 이 기록 좌표로 얼마인지. */
const padPixel = ({ frame, paper }: Magnifier): number => frame.w / (paper.getBoundingClientRect().width || 1);

function padPoint({ frame, paper, s: { base } }: Magnifier, { clientX, clientY }: PointerEvent): Point {
  const { left, top, width, height } = paper.getBoundingClientRect();
  return [
    within(frame.x + ((clientX - left) / (width || 1)) * frame.w, base.w),
    within(frame.y + ((clientY - top) / (height || 1)) * frame.h, base.h),
  ];
}

/** 칸에서 짚은 곳과 같은 도면 자리를 누른 것처럼 사건을 만든다. */
function sameOnBoard(mag: Magnifier, event: PointerEvent, type: string): PointerEvent {
  const [x, y] = padPoint(mag, event);
  const { left, top, width, height } = boardRect(mag);
  const { base } = mag.s;
  const { button, buttons, pressure } = event;
  return new PointerEvent(type, {
    bubbles: true, cancelable: true, pointerId: FORWARD_ID, pointerType: event.pointerType === 'mouse' ? 'mouse' : 'pen', isPrimary: true,
    clientX: left + (x / base.w) * width, clientY: top + (y / base.h) * height, button, buttons, pressure,
  });
}

/** 화살표 · 텍스트 · 화이트 네모는 도면 쪽에서 그대로 쓰게 넘긴다. */
function forward(mag: Magnifier, event: PointerEvent, type = event.type): void {
  const { s, inside: { stage } } = mag;
  const chosen = s.width;
  const made = sameOnBoard(mag, event, type);
  s.width = thin(mag, chosen);
  mag.forwarding = true;
  try {
    stage.dispatchEvent(made);
  } finally {
    mag.forwarding = false;
    s.width = chosen;
    // 가늘게 바꾼 사이에 굵기 밀대가 작게 그려졌을 수 있다.
    mag.onChange?.();
  }
  afterForward(mag, event, type, FORWARD_ID);
}

/** 쓰는 중인 선을 칸과 도면에 함께 그린다. `line` 을 주면 색과 굵기도 맞춘다. */
function drawWet({ wet, over }: Magnifier, d: string, line?: Line): void {
  for (const path of [wet, over?.wet]) {
    if (!path) continue;
    path.setAttribute('d', d);
    if (line) dress(path, line);
  }
}

function dress(path: SVGPathElement, { stroke, strokeWidth, opacity }: Line): void {
  path.setAttribute('stroke', stroke);
  path.setAttribute('stroke-width', String(strokeWidth));
  path.setAttribute('opacity', String(opacity || 1));
}

function erase(mag: Magnifier, touching: Touching, event: PointerEvent): void {
  const { s, inside } = mag;
  const [x, y] = padPoint(mag, event);
  const hit = eraser.at(s.objs, x, y, s.eraser, padPixel(mag));
  if (!hit.length) return;
  if (!touching.pushed) inside.push();
  touching.pushed = true;
  hit.forEach((index) => s.objs.splice(index, 1));
  inside.paint();
}

const goesToBoard = (tool: Tool, mode: string): boolean => tool === 'arrow' || tool === 'text' || (tool === 'white' && mode === 'rect');

/** `touched` 는 닿은 것을 이미 가렸다는 뜻이다. 누름 없이 닿은 펜이 그렇다. */
function begin(mag: Magnifier, event: PointerEvent, touched: boolean): void {
  const { s, box, ink } = mag;
  if (!mag.on || isLocked(mag) || s.active || event.pointerType === 'touch' || isOtherButton(event)) return;
  const tool = touch.rub(event) ? 'erase' : s.tool;
  if (goesToBoard(tool, s.wmode)) {
    mag.passing = event.pointerId;
    grab(box, event.pointerId);
    forward(mag, event);
    return;
  }
  if (!touched && touch.down(event) !== 'ok') return;
  event.preventDefault();
  ink.commitText();
  grab(box, event.pointerId);
  const touching: Touching = { id: event.pointerId, tool, pushed: false, at: padPoint(mag, event), x: event.clientX, y: event.clientY };
  s.active = mag.touching = touching;
  if (tool === 'erase') erase(mag, touching, event);
  else beginLine(mag, touching);
}

function beginLine(mag: Magnifier, touching: Touching): void {
  const { s, inside } = mag;
  if (inside.full()) {
    s.active = null;
    return;
  }
  inside.push();
  const line = inside.startObj(touching.at) as Line;
  line.strokeWidth = thin(mag, line.strokeWidth);
  touching.obj = touching.first = line;
  touching.from = s.objs.length;
  s.objs.push(line);
  drawWet(mag, trace(line.points, 1), line);
}

/** 누름 없이 닿은 펜이면 새 선을 연다. */
function beginLate(mag: Magnifier, event: PointerEvent): boolean {
  if (mag.s.active || !mag.on || event.pointerType === 'touch' || touch.move(event, null) !== 'start') return false;
  begin(mag, event, true);
  return true;
}

/** 이 사건의 펜이 칸에서 쓰는 중인 것이면 그것을 준다. */
function mine({ s, touching }: Magnifier, id: number): Touching | null {
  return touching && s.active === touching && touching.id === id ? touching : null;
}

const pointsOf = (object: InkObject | undefined): number[] => (object && 'points' in object ? object.points : []);

function lengthen(mag: Magnifier, touching: Touching, event: PointerEvent): void {
  const { s, inside } = mag;
  const boardPixel = s.px;
  // 칸이 크게 보이는 만큼 점을 촘촘히 남긴다.
  s.px = padPixel(mag);
  const joined = typeof event.getCoalescedEvents === 'function' ? event.getCoalescedEvents() : [];
  (joined.length ? joined : [event]).forEach((each) => inside.addPoint(touching, padPoint(mag, each)));
  s.px = boardPixel;
  drawWet(mag, s.objs.slice(touching.from).map((object) => trace(pointsOf(object), 1)).join(''));
}

/** 앞의 기록이 그대로면 새로 쓴 것만 붙이고, 아니면 모두 다시 그린다. */
function finish(mag: Magnifier, touching: Touching): void {
  const { s, inside } = mag;
  const { obj, first, from = 0 } = touching;
  s.active = null;
  drawWet(mag, '');
  if (!obj) return;
  const points = pointsOf(obj);
  // 콕 찍기만 했으면 점 하나를 더해 선으로 만든다.
  if (points.length === 2) points.push(tenth((points[0] as number) + 0.5), tenth((points[1] as number) + 0.5));
  if (!s.svg || s.objs[from] !== first || s.svg.children.length !== from) {
    inside.paint();
    return;
  }
  for (let index = from; index < s.objs.length; index += 1) s.lastG = s.svg.appendChild(inside.draw(s.objs[index] as InkObject, index));
  inside.changed();
}

export const padDown = (mag: Magnifier, event: PointerEvent): void => begin(mag, event, false);

export function padMove(mag: Magnifier, event: PointerEvent): void {
  if (mag.passing === event.pointerId) { forward(mag, event); return; }
  if (beginLate(mag, event)) return;
  const touching = mine(mag, event.pointerId);
  if (!touching) return;
  if (touch.move(event, touching) === 'end') { finish(mag, touching); return; }
  event.preventDefault();
  if (touching.tool === 'erase') erase(mag, touching, event);
  else lengthen(mag, touching, event);
}

export function padUp(mag: Magnifier, event: PointerEvent): void {
  if (mag.passing === event.pointerId) {
    mag.passing = null;
    forward(mag, event, event.type === 'pointerup' ? 'pointerup' : 'pointercancel');
    return;
  }
  if (beginLate(mag, event)) return;
  const touching = mine(mag, event.pointerId);
  if (touching) finish(mag, touching);
}
