/** 지우개의 크기를 고르고, 지우개가 어느 기록에 닿았는지 가린다. 닿은 기록은 통째로 지운다. */

import { between, toBox, toSegment } from './distance';
import type { Ink, InkObject, Label, Tool } from './types';
import * as white from './white';

/** 화면에 보이는 반지름(CSS px). 도면을 키워도 손끝 느낌이 같다. */
export const SIZES = { small: 6, normal: 16, large: 32 };
type Size = keyof typeof SIZES;

const KEY = 'foms.production.pen.eraser';

export const has = (value: unknown): value is Size => typeof value === 'string' && Object.prototype.hasOwnProperty.call(SIZES, value);

export function load(): Size {
  try {
    const saved = localStorage.getItem(KEY);
    return has(saved) ? saved : 'normal';
  } catch {
    return 'normal';
  }
}

export function save(size: string): void {
  try {
    localStorage.setItem(KEY, size);
  } catch { /* 저장하지 못해도 이번 판에서는 고른 크기로 쓴다. */ }
}

function touchesLine(points: number[], x: number, y: number, limit: number): boolean {
  let [fromX, fromY] = points as [number, number];
  if (points.length < 4) return points.length >= 2 && between(x, y, fromX, fromY) <= limit;
  for (let index = 2; index + 1 < points.length; index += 2) {
    const toX = points[index] as number;
    const toY = points[index + 1] as number;
    // 가로나 세로로 이미 멀면 거리를 재지 않는다.
    const far = Math.min(fromX, toX) - limit > x || Math.max(fromX, toX) + limit < x
      || Math.min(fromY, toY) - limit > y || Math.max(fromY, toY) + limit < y;
    if (!far && toSegment(x, y, fromX, fromY, toX, toY) <= limit) return true;
    fromX = toX;
    fromY = toY;
  }
  return false;
}

/** 글이 차지하는 자리를 어림한다. 한글은 글자 크기만큼, 영문은 그 0.6 배로 본다. */
function touchesText({ x: left, y: bottom, text, fontSize }: Label, x: number, y: number, radius: number): boolean {
  const size = fontSize || 38;
  let width = 0;
  for (let index = 0; index < text.length; index += 1) width += text.charCodeAt(index) > 255 ? size : size * 0.6;
  return toBox(x, y, left, bottom - size, left + width, bottom + size * 0.2) <= radius;
}

function touches(object: InkObject, x: number, y: number, radius: number): boolean {
  if (object.type === 'rect') return white.hit(object, x, y, radius);
  if (object.type === 'text') return touchesText(object, x, y, radius);
  return touchesLine(object.points, x, y, radius + (object.strokeWidth || 0) / 2);
}

/** 닿은 기록의 번호. 앞에서부터 지우면 번호가 밀리므로 큰 번호부터 준다. */
export function hits(objects: InkObject[], x: number, y: number, radius: number): number[] {
  const found: number[] = [];
  for (let index = objects.length - 1; index >= 0; index -= 1) {
    if (touches(objects[index] as InkObject, x, y, radius)) found.push(index);
  }
  return found;
}

/** `scale` 은 화면 1px 이 기록 좌표로 얼마인지다. */
export function at(objects: InkObject[], x: number, y: number, size: string, scale: number): number[] {
  return hits(objects, x, y, SIZES[has(size) ? size : 'normal'] * scale);
}

/** 도구 줄을 맞춘다. 지우개면 굵기 밀대 자리에 크기 단추 셋을 보인다. */
export function sync(viewer: Element, tool: Tool, size: string, mode: string): void {
  const sizes = viewer.querySelector<HTMLElement>('[data-pp-eraser-sizes]');
  if (sizes) sizes.hidden = tool !== 'erase';
  const slider = viewer.querySelector<HTMLElement>('[data-pp-width-slider]');
  if (slider) slider.hidden = tool === 'erase';
  viewer.querySelector('[data-pp-widths]')?.classList.remove('is-off');
  white.sync(viewer, tool, mode);
  viewer.querySelectorAll('[data-pp-eraser]').forEach((button) => {
    button.setAttribute('aria-pressed', String(button.getAttribute('data-pp-eraser') === size));
  });
}

/** 굵기 밀대의 값과, 지금 화면에서 그어질 굵기를 보여 주는 점을 맞춘다. */
export function width(viewer: Element, ink: Pick<Ink, 'get' | 'base' | 'native'>): void {
  const chosen = ink.get('width');
  const range = viewer.querySelector<HTMLInputElement>('[data-pp-width-range]');
  if (range && range.value !== String(chosen)) range.value = String(chosen);
  const shown = ink.native().s.svg?.getBoundingClientRect().width ?? 0;
  const drawn = chosen * (shown > 0 ? shown / ink.base().w : 1);
  const radius = String(Math.round(Math.max(0.5, Math.min(12, drawn / 2)) * 100) / 100);
  const dot = viewer.querySelector('[data-pp-width-dot]');
  if (dot && dot.getAttribute('r') !== radius) dot.setAttribute('r', radius);
}
