/** 가로 막대와 쌓은 세로 막대를 그린다. 폭은 놓인 자리에 맞춘다. */

import { add } from '../dom';
import { won } from '../words';
import { acrossPath, hitGroup, newCanvas, plainPath, shape, uprightPath } from './shapes';
import type { Tip } from './shapes';

export interface AcrossBar {
  label: string;
  value: number;
  /** 막대 끝에 적는 글. */
  end: string;
  tip: Tip;
}

/** 가로 막대의 치수. */
export interface AcrossSize {
  /** 이름 자리의 가장 좁은 폭. */
  labelWidth: number;
  /** 한 줄의 높이. */
  pitch: number;
  thick: number;
  /** 막대 끝 글의 자리. */
  endWidth: number;
}

export interface Column {
  /** 아래에 적는 글. */
  tick: string | number;
  /** 몇 칸마다 아래 글을 적는지. */
  every: number;
  total: number;
  /** 아래부터 쌓는 값. 차례가 색 번호다. */
  values: readonly number[];
  tip: Tip;
}

const HEIGHT = 230;
const LEFT = 54;
const RIGHT = 6;
const TOP = 10;
const BOTTOM = 26;
const PLOT_HEIGHT = HEIGHT - BOTTOM - TOP;

/** 긴 이름이 있으면 이름 자리를 넓히되 전체의 4할을 넘지 않는다. */
function labelWidthOf(bars: readonly AcrossBar[], width: number, least: number): number {
  const longest = bars.reduce((most, { label }) => Math.max(most, label.length), 0);
  return Math.min(Math.floor(width * 0.4), Math.max(least, longest * 15 + 6));
}

export function drawAcross(place: HTMLElement, bars: readonly AcrossBar[], size: AcrossSize, label: string): void {
  const { pitch, thick } = size;
  const width = Math.max(320, place.clientWidth || 380);
  const left = labelWidthOf(bars, width, size.labelWidth);
  const plotWidth = width - left - size.endWidth;
  const most = Math.max(1, ...bars.map(({ value }) => value));
  const canvas = newCanvas(place, width, bars.length * pitch + 8, label);
  bars.forEach((bar, at) => {
    const y = 4 + at * pitch + (pitch - thick) / 2;
    const length = Math.max(0, bar.value) / most * plotWidth;
    const textY = y + thick / 2 + 5;
    const path = length > 0 && shape('path', {
      d: acrossPath({ x: left, y, width: Math.max(1, length), height: thick }), class: 's-ipc-bar s-ipc-bar--1',
    });
    canvas.appendChild(add(hitGroup(bar.tip),
      shape('rect', { x: 0, y: y - (pitch - thick) / 2, width, height: pitch, class: 's-ipc-hitbg' }),
      shape('text', { x: left - 10, y: textY, 'text-anchor': 'end', class: 's-ipc-text s-ipc-text--name' }, bar.label),
      path,
      shape('text', { x: left + length + 8, y: textY, class: 's-ipc-text s-ipc-text--val' }, bar.end)));
  });
}

/** 1 · 2 · 5 · 10 으로 떨어지는 눈금 간격. */
function niceStep(rough: number): number {
  const power = 10 ** Math.floor(Math.log10(Math.max(1, rough)));
  const lead = rough / power;
  return ([1, 2, 5].find((step) => lead <= step) ?? 10) * power;
}

function stepOf(most: number): number {
  const step = most > 2000000 ? 1000000 : most > 800000 ? 500000 : 200000;
  return most / step > 6 ? niceStep(most / 4) : step;
}

function drawGrid(canvas: SVGSVGElement, width: number, top: number, step: number): void {
  for (let value = 0; value <= top; value += step) {
    const y = TOP + PLOT_HEIGHT - value / top * PLOT_HEIGHT;
    add(canvas,
      shape('line', { x1: LEFT, x2: width - RIGHT, y1: y, y2: y, class: 's-ipc-grid' }),
      shape('text', { x: LEFT - 8, y: y + 5, 'text-anchor': 'end', class: 's-ipc-text' }, value === 0 ? '0' : `${won(value / 10000)}만`));
  }
}

/** 값이 있는 것만 아래부터 쌓는다. 사이는 2px 띄우고 맨 위만 둥글게 한다. */
function stack(values: readonly number[], x: number, width: number, top: number): SVGPathElement[] {
  const filled = values.map((value, at) => ({ value, color: at + 1 })).filter(({ value }) => value > 0);
  let floor = TOP + PLOT_HEIGHT;
  return filled.map(({ value, color }, at) => {
    const height = value / top * PLOT_HEIGHT;
    const box = { x, y: floor - height, width, height: Math.max(1, height - (at > 0 ? 2 : 0)) };
    floor -= height;
    const path = at === filled.length - 1 ? uprightPath(box) : plainPath(box);
    return shape('path', { d: path, class: `s-ipc-bar s-ipc-bar--${color}` });
  });
}

export function drawColumns(place: HTMLElement, columns: readonly Column[], label: string): void {
  const width = Math.max(360, place.clientWidth || 600);
  const most = Math.max(1, ...columns.map(({ total }) => total));
  const step = stepOf(most);
  const top = Math.ceil(most / step) * step;
  const canvas = newCanvas(place, width, HEIGHT, label);
  drawGrid(canvas, width, top, step);
  const slot = (width - LEFT - RIGHT) / columns.length;
  const thick = Math.max(4, Math.min(24, slot - 2));
  columns.forEach(({ tick, every, values, tip }, at) => {
    const x = LEFT + at * slot + (slot - thick) / 2;
    canvas.appendChild(add(hitGroup(tip),
      shape('rect', { x: LEFT + at * slot, y: TOP, width: slot, height: PLOT_HEIGHT, class: 's-ipc-hitbg' }),
      ...stack(values, x, thick, top)));
    if (at % every !== 0) return;
    canvas.appendChild(shape('text', { x: x + thick / 2, y: HEIGHT - 6, 'text-anchor': 'middle', class: 's-ipc-text' }, tick));
  });
}
