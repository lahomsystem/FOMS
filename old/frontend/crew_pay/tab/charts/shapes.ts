/** 그래프를 이루는 SVG 조각과 막대마다의 설명. */

import { make } from '../dom';

const SVG = 'http://www.w3.org/2000/svg';
const CORNER = 4;

/** 막대에 마우스를 올리면 뜨는 설명. */
export interface Tip {
  title: string;
  rows: TipRow[];
}
/** 이름, 값, 색 번호. 색 번호가 있으면 앞에 색 상자를 둔다. */
export type TipRow = readonly [name: string, text: string, color?: number];

export interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

const tips = new WeakMap<Element, Tip>();

export const tipOf = (group: Element): Tip | undefined => tips.get(group);

export function shape<K extends keyof SVGElementTagNameMap>(
  tag: K, attributes: Record<string, string | number>, text?: string | number,
): SVGElementTagNameMap[K] {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, String(value));
  if (text !== undefined) node.textContent = String(text);
  return node;
}

/** 오른쪽 끝의 두 귀만 둥근 가로 막대. */
export function acrossPath({ x, y, width, height }: Box): string {
  const r = Math.min(CORNER, height / 2, width);
  if (!r) return plainPath({ x, y, width, height });
  return `M${x},${y}h${width - r}a${r},${r} 0 0 1 ${r},${r}v${height - 2 * r}a${r},${r} 0 0 1 ${-r},${r}h${-(width - r)}z`;
}

/** 위쪽 끝의 두 귀만 둥근 세로 막대. */
export function uprightPath({ x, y, width, height }: Box): string {
  const r = Math.min(CORNER, width / 2, height);
  if (!r) return plainPath({ x, y, width, height });
  return `M${x},${y + height}v${-(height - r)}a${r},${r} 0 0 1 ${r},${-r}h${width - 2 * r}a${r},${r} 0 0 1 ${r},${r}v${height - r}z`;
}

export function plainPath({ x, y, width, height }: Box): string {
  return `M${x},${y}h${width}v${height}h${-width}z`;
}

/** 마우스와 Tab 이 닿는 칸 하나. */
export function hitGroup(tip: Tip): SVGGElement {
  const group = shape('g', { tabindex: 0, class: 's-ipc-hit' });
  tips.set(group, tip);
  group.setAttribute('aria-label', `${tip.title} ${tip.rows.map(([name, text]) => `${name} ${text}`).join(', ')}`);
  return group;
}

/** 자리를 비우고 새 그림판을 넣는다. */
export function newCanvas(place: HTMLElement, width: number, height: number, label: string): SVGSVGElement {
  const canvas = shape('svg', { width, height, viewBox: `0 0 ${width} ${height}`, role: 'img', 'aria-label': label });
  place.textContent = '';
  place.appendChild(canvas);
  return canvas;
}

/** 그릴 것이 없으면 까닭을 적는다. */
export function sayEmpty(place: HTMLElement, text: string): void {
  place.textContent = '';
  place.appendChild(make('div', 's-ipc-empty', text));
}
