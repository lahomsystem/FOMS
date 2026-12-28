/** 앱이 펜으로 그린 획과 펜 사건을 판에 넣는다. */
import { tenth } from './ink-draw';
import { type AppMessage, post } from './native-app';
import { type Joined, isLocked, magnified, magnifier } from './native-board';
import type { BoardInside, Line, Point, Size, Tool } from './types';

/** 앱이 보낸 사건의 펜 번호. 진짜 펜의 번호와 겹치지 않는다. */
const FEED_ID = 9001;
const SEEN_MAX = 64;

const EVENTS: Record<string, string> = { down: 'pointerdown', move: 'pointermove', up: 'pointerup' };

const isNumber = (value: unknown): boolean => Number.isFinite(Number(value));

const within = (value: number, most: number): number => tenth(Math.max(0, Math.min(most, value)));

/** 읽을 수 없는 점은 버리고 나머지는 판 안으로 당긴다. */
function pointsOf(sent: (Point | null)[], { w, h }: Size): Point[] {
  return sent.flatMap((at): Point[] => (at && isNumber(at[0]) && isNumber(at[1]) ? [[within(Number(at[0]), w), within(Number(at[1]), h)]] : []));
}

/** 앱의 점을 도면 자리로 바꾼다. 돋보기 칸에서 쓴 점은 칸이 보여 주는 틀만큼 옮긴다. */
function onDrawing(sent: (Point | null)[], base: Size): Point[] {
  const view = magnified();
  if (!view) return pointsOf(sent, base);
  return pointsOf(sent, { w: view.fw, h: view.fh }).map(([x, y]) => [tenth(x + view.fx), tenth(y + view.fy)]);
}

/** 형광펜과 화이트 붓은 그 모양으로, 나머지는 펜으로 선을 시작한다. */
function startLine({ s, startObj }: BoardInside, at: Point): Line {
  const chosen: Tool = s.tool;
  if (chosen !== 'marker' && !(chosen === 'white' && s.wmode !== 'rect')) s.tool = 'pen';
  const line = startObj(at) as Line;
  s.tool = chosen;
  if (magnified()) line.strokeWidth = magnifier()?.width(line.strokeWidth) ?? line.strokeWidth;
  return line;
}

/** 앱의 점은 이미 다듬어져 있어 화면 1px 로 거르면 작은 글씨가 뭉개진다. 기기 점의 4분의 1 보다 가까운 것만 거른다. */
function addPoints({ s, addPoint }: BoardInside, svg: Element, line: Line, points: Point[]): void {
  const view = magnified();
  const screenPx = s.base.w / (svg.getBoundingClientRect().width || 1);
  const appPx = view ? view.fw / (view.rect.w || 1) : screenPx;
  const touching: { obj?: Line } = { obj: line };
  s.px = appPx / ((window.devicePixelRatio || 1) * 4);
  s.objs.push(line);
  points.forEach((at) => addPoint(touching, at));
  s.px = screenPx;
  const last = touching.obj ?? line;
  const [x = 0, y = 0] = last.points;
  if (last.points.length === 2) last.points.push(tenth(x + 0.5), tenth(y + 0.5));
}

/** 앞의 기록이 그대로 그려져 있으면 새 것만 붙이고, 아니면 모두 다시 그린다. */
function show({ s, draw, changed, paint }: BoardInside, svg: Element, from: number): void {
  if (svg.children.length !== from) { paint(); return; }
  s.objs.slice(from).forEach((object, nth) => { s.lastG = svg.appendChild(draw(object, from + nth)); });
  changed();
}

/** 앱은 이 답을 받고 제 선을 지운다. 붙인 선이 화면에 그려진 다음에 답해야 글씨가 깜빡이지 않는다. */
function answerWhenPainted(id: number): void {
  window.requestAnimationFrame(() => { window.requestAnimationFrame(() => post({ t: 'ack', id })); });
}

function addStroke(board: Joined, svg: Element, id: number, points: Point[]): void {
  const { ink, inside, seen } = board;
  const [first, ...rest] = points;
  if (!first) return;
  ink.commitText();
  if (inside.full()) return;
  inside.push();
  const from = inside.s.objs.length;
  addPoints(inside, svg, startLine(inside, first), rest);
  show(inside, svg, from);
  seen.push(id);
  if (seen.length > SEEN_MAX) seen.shift();
  answerWhenPainted(id);
}

/** 획 하나를 넣는다. 같은 번호가 다시 오면 답만 하고, 잠겨 있으면 답하지 않는다. */
export function takeStroke(board: Joined, { id, pts }: AppMessage): void {
  const { s } = board.inside;
  if (typeof id !== 'number' || !Number.isInteger(id) || !Array.isArray(pts)) return;
  if (board.seen.includes(id)) { post({ t: 'ack', id }); return; }
  if (!board.open || !s.svg || isLocked(board)) return;
  addStroke(board, s.svg, id, onDrawing(pts as (Point | null)[], s.base));
}

let feeding = false;

/** 앱이 넘긴 사건을 판에 넣는 중인지. 이때 온 펜은 앱이 맡은 펜으로 보지 않는다. */
export const isFeeding = (): boolean => feeding;

/** 화살표 · 지우개 · 글은 앱이 그리지 않고 펜 사건을 넘긴다. 진짜 펜처럼 판에 보낸다. */
export function feed({ inside }: Joined, { kind, x, y }: AppMessage): void {
  const type = EVENTS[String(kind)];
  if (!type || !isNumber(x) || !isNumber(y)) return;
  const touching = type !== 'pointerup';
  const init: PointerEventInit = {
    bubbles: true, cancelable: true, pointerId: FEED_ID, pointerType: 'pen', isPrimary: true, clientX: Number(x), clientY: Number(y),
    button: type === 'pointermove' ? -1 : 0, buttons: touching ? 1 : 0, pressure: touching ? 0.5 : 0,
  };
  feeding = true;
  try {
    if (magnified()) magnifier()?.feed(type, init);
    else inside.stage.dispatchEvent(new PointerEvent(type, init));
  } catch { /* 한 사건을 못 넘겨도 다음 사건은 받는다 */ } finally {
    feeding = false;
  }
}
