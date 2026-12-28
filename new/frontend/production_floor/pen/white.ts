/** 형광펜의 색과 굵기, 도면을 하얗게 가리는 화이트(붓 · 네모), 사람마다 고른 굵기를 맡는다. 굵기 범위는 서버의 기록 검사와 같아야 한다. */

import { toBox } from './distance';
import type { Board, Box, Choices, InkObject, Line, Point, Tool } from './types';

type Sized = 'pen' | 'marker' | 'white';

interface Range {
  min: number;
  max: number;
  step: number;
  label: string;
}

/** 그림 요소를 만들어 주는 함수. 판을 그리는 쪽이 넘긴다. */
type Make = (tag: 'rect', attributes: Record<string, string | number>) => SVGElement;

export const MARKERS = ['#ffd400', '#22e06b', '#ff5fb4'] as const;
export const WHITE = '#ffffff';
export const RANGE: Record<Sized, Range> = {
  marker: { min: 8, max: 40, step: 2, label: '형광펜 굵기' },
  white: { min: 4, max: 60, step: 2, label: '화이트 굵기' },
  pen: { min: 1, max: 9, step: 0.5, label: '펜 굵기' },
};
const MARKER_OPACITY = 0.4;
/** 이보다 가는 네모는 잘못 찍은 것으로 보고 버린다. */
const MIN_BOX = 4;

const round = (value: number): number => Math.round(value * 10) / 10;
/** 지금 도구가 쓰는 굵기의 이름. 굵기를 따로 갖지 않는 도구는 펜 굵기를 쓴다. */
const sizedBy = (tool: string): Sized => (tool === 'marker' || tool === 'white' ? tool : 'pen');
const isMarkerColor = (value: unknown): boolean => MARKERS.some((color) => color === value);

function okWidth(value: unknown, { min, max }: Range): value is number {
  return typeof value === 'number' && value >= min && value <= max && Math.abs(value * 20 - Math.round(value * 20)) < 1e-6;
}

/** 태블릿 한 대를 여럿이 써도 굵기가 섞이지 않게 로그인한 사람의 번호를 붙인다. */
function widthKey(): string {
  return `foms.production.pen.width.${document.querySelector('#foms-sw-config')?.getAttribute('data-foms-subject') || '0'}`;
}

function savedWidths(): Record<string, unknown> {
  try {
    return (JSON.parse(localStorage.getItem(widthKey()) ?? 'null') || {}) as Record<string, unknown>;
  } catch {
    return {};
  }
}

function keepWidth(name: Sized, width: number): void {
  try {
    const all = savedWidths();
    all[name] = width;
    localStorage.setItem(widthKey(), JSON.stringify(all));
  } catch { /* 저장하지 못해도 이번 판에서는 고른 굵기로 쓴다. */ }
}

export function init(s: Board): void {
  const saved = savedWidths();
  const pick = (name: Sized, basic: number): number => {
    const width = saved[name];
    return okWidth(width, RANGE[name]) ? width : basic;
  };
  s.mcolor = MARKERS[0];
  s.wmode = 'brush';
  s.width = pick('pen', s.width);
  s.mwidth = pick('marker', 24);
  s.wwidth = pick('white', 24);
}

/** 판에서 고른 값을 읽는다. 형광펜과 화이트를 쓰는 중이면 색과 굵기는 그 도구의 것이다. */
export function get<K extends keyof Choices>(s: Board, name: K): Choices[K];
export function get(s: Board, name: keyof Choices): Choices[keyof Choices] {
  if (name === 'color' && s.tool === 'marker') return s.mcolor;
  if (name === 'width' && s.tool === 'marker') return s.mwidth;
  if (name === 'width' && s.tool === 'white') return s.wwidth;
  return s[name];
}

/** 펜 굵기는 남겨 두기만 하고 false 를 돌려준다. 판에 넣는 것은 부르는 쪽이 한다. */
function setWidth(s: Board, value: unknown): boolean {
  const name = sizedBy(s.tool);
  const good = okWidth(value, RANGE[name]);
  if (good) keepWidth(name, value);
  if (good && name === 'marker') s.mwidth = value;
  if (good && name === 'white') s.wwidth = value;
  return name !== 'pen';
}

/** 여기서 맡는 값이면 넣고 true, 아니면 false 를 돌려준다. */
export function set(s: Board, name: keyof Choices, value: string | number): boolean {
  if (name === 'wmode' && (value === 'brush' || value === 'rect')) {
    s.wmode = value;
    return true;
  }
  if (name === 'color' && s.tool === 'marker' && isMarkerColor(value)) {
    s.mcolor = String(value);
    return true;
  }
  return name === 'width' && setWidth(s, value);
}

/** 누른 자리에서 새 기록을 시작한다. 형광펜과 화이트가 아니면 null 이다. */
export function start(s: Board, [x, y]: Point): Line | Box | null {
  if (s.tool === 'marker') return { type: 'pen', points: [x, y], stroke: s.mcolor, strokeWidth: s.mwidth, opacity: MARKER_OPACITY };
  if (s.tool !== 'white') return null;
  if (s.wmode === 'rect') return { type: 'rect', x, y, w: 0, h: 0, fill: WHITE };
  return { type: 'pen', points: [x, y], stroke: WHITE, strokeWidth: s.wwidth };
}

/** 끌어서 네모를 만드는 중인지. */
export const box = (s: Pick<Board, 'tool' | 'wmode'>): boolean => s.tool === 'white' && s.wmode === 'rect';

/** 서버에서 받은 네모가 그릴 수 있는 것인지. */
export function ok(object: object): object is Box {
  const { type, x, y, w, h } = object as Partial<Box>;
  return type === 'rect' && [x, y, w, h].every((value) => Number.isFinite(value)) && Number(w) > 0 && Number(h) > 0;
}

export const small = (object: InkObject | null | undefined): boolean => object?.type === 'rect' && (object.w < MIN_BOX || object.h < MIN_BOX);

const shape = (rect: Box): Record<string, string | number> => ({ x: rect.x, y: rect.y, width: rect.w, height: rect.h, fill: rect.fill || WHITE });

/** 누른 자리와 지금 자리로 네모를 다시 잡고, 화면에 그려 둔 네모도 맞춘다. */
export function drag(rect: Box, [fromX, fromY]: Point, [toX, toY]: Point, drawn: Element | null): void {
  rect.x = round(Math.min(fromX, toX));
  rect.y = round(Math.min(fromY, toY));
  rect.w = round(Math.abs(toX - fromX));
  rect.h = round(Math.abs(toY - fromY));
  const node = drawn?.firstElementChild;
  if (node) for (const [name, value] of Object.entries(shape(rect))) node.setAttribute(name, String(value));
}

export const svg = (rect: Box, make: Make): SVGElement => make('rect', { ...shape(rect), 'pointer-events': 'none' });

export function fill2d(canvas: CanvasRenderingContext2D, rect: Box, scale: number): void {
  canvas.fillStyle = rect.fill || WHITE;
  canvas.fillRect(rect.x * scale, rect.y * scale, rect.w * scale, rect.h * scale);
}

/** 지우개 원이 네모에 닿았는지. */
export const hit = ({ x: left, y: top, w, h }: Box, x: number, y: number, radius: number): boolean => toBox(x, y, left, top, left + w, top + h) <= radius;

/** 값이 같으면 두어, 펜이 닿을 때 화면을 다시 그리지 않게 한다. */
function setIfNew(node: Element, name: string, value: string): void {
  if (node.getAttribute(name) !== value) node.setAttribute(name, value);
}

/** 도구 줄을 맞춘다. 형광펜이면 형광 세 색을, 화이트면 붓과 네모 단추를 보이고, 굵기 밀대의 범위를 도구에 맞춘다. */
export function sync(viewer: Element, tool: Tool, mode: string): void {
  viewer.querySelectorAll<HTMLElement>('[data-pp-colors] [data-pp-color]').forEach((color) => {
    const hidden = isMarkerColor(color.getAttribute('data-pp-color')) !== (tool === 'marker');
    if (color.hidden !== hidden) color.hidden = hidden;
  });
  const modes = viewer.querySelector<HTMLElement>('[data-pp-white-modes]');
  if (modes) modes.hidden = tool !== 'white';
  const slider = viewer.querySelector<HTMLElement>('[data-pp-width-slider]');
  if (slider && tool === 'white' && mode === 'rect') slider.hidden = true;
  viewer.querySelectorAll('[data-pp-wmode]').forEach((button) => {
    setIfNew(button, 'aria-pressed', String(button.getAttribute('data-pp-wmode') === mode));
  });
  const range = viewer.querySelector('[data-pp-width-range]');
  if (!range) return;
  const { min, max, step, label } = RANGE[sizedBy(tool)];
  for (const [name, value] of Object.entries({ min, max, step, 'aria-label': label })) setIfNew(range, name, String(value));
}
