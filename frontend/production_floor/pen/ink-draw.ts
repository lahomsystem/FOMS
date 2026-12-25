/** 기록 하나를 SVG 로 그린다. */
import { trace } from './trace';
import type { InkObject, Label, Line } from './types';
import * as white from './white';

export const FAMILY = 'sans-serif';

/** 기록 좌표는 소수 첫째 자리까지만 남긴다. */
export const tenth = (value: number): number => Math.round(value * 10) / 10;

export function svgNode<K extends keyof SVGElementTagNameMap>(tag: K, attrs: Record<string, string | number>): SVGElementTagNameMap[K] {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, String(value));
  return node;
}

/** 화살촉의 세 점. 끝점과 양쪽 날개다. */
export function arrowHead(points: number[], width: number): number[] {
  const [startX = 0, startY = 0, x = 0, y = 0] = points;
  const angle = Math.atan2(y - startY, x - startX);
  const length = 12 + width * 3;
  const wing = (turn: number): number[] => [tenth(x - length * Math.cos(angle + turn)), tenth(y - length * Math.sin(angle + turn))];
  return [x, y, ...wing(-0.45), ...wing(0.45)];
}

function pairs(points: number[]): string {
  const out: string[] = [];
  for (let index = 0; index + 1 < points.length; index += 2) out.push(`${points[index]},${points[index + 1]}`);
  return out.join(' ');
}

function labelNode({ x, y, fill, fontSize, text }: Label): SVGTextElement {
  const node = svgNode('text', { x, y, fill, 'font-size': fontSize, 'font-weight': 700, 'font-family': FAMILY });
  node.textContent = text;
  return node;
}

/** 보이지 않는 굵은 선을 밑에 깔아 가는 선도 쉽게 짚이게 한다. */
function lineNodes(line: Line): SVGElement[] {
  const d = trace(line.points, 1);
  const { stroke, strokeWidth } = line;
  const handle = svgNode('path', { d, fill: 'none', stroke: 'transparent', 'stroke-width': Math.max(30, strokeWidth + 16), 'pointer-events': 'stroke' });
  const shown = svgNode('path', { d, fill: 'none', stroke, 'stroke-width': strokeWidth, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'pointer-events': 'none' });
  if (line.opacity) shown.setAttribute('opacity', String(line.opacity));
  if (line.type !== 'arrow') return [handle, shown];
  return [handle, shown, svgNode('polygon', { points: pairs(arrowHead(line.points, strokeWidth)), fill: stroke, 'pointer-events': 'none' })];
}

function nodesOf(object: InkObject): SVGElement[] {
  if (object.type === 'rect') return [white.svg(object, svgNode)];
  return object.type === 'text' ? [labelNode(object)] : lineNodes(object);
}

export function drawObject(object: InkObject, index: number): SVGGElement {
  const group = svgNode('g', { 'data-pp-o': index });
  nodesOf(object).forEach((node) => group.appendChild(node));
  return group;
}

const isNumber = (value: unknown): boolean => Number.isFinite(Number(value));

/** 서버에서 받은 것 가운데 그릴 수 있는 것인지. 값의 한도는 서버가 이미 보았다. */
export function drawable(value: unknown): value is InkObject {
  if (!value || typeof value !== 'object') return false;
  const object = value as { type?: unknown; text?: unknown; x?: unknown; y?: unknown; points?: unknown };
  if (object.type === 'text') return typeof object.text === 'string' && isNumber(object.x) && isNumber(object.y);
  if (object.type === 'rect') return white.ok(value as Parameters<typeof white.ok>[0]);
  return (object.type === 'pen' || object.type === 'arrow') && Array.isArray(object.points) && object.points.length >= 4;
}
