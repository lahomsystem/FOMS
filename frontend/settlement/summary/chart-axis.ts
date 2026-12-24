/** 차트가 함께 쓰는 축과 선. 폭에 맞춰 그리므로 폭이 바뀌면 다시 그려야 한다. */

import { makeSvg } from '../lib/dom';
import { formatTick } from '../lib/money';
import type { TipRow } from './tooltip';

export interface ChartOptions {
  height: number;
  /** 화면을 읽어 주는 프로그램이 읽을 차트 이름. */
  name: string;
  tipTitle: (index: number) => string;
  tipRows: (index: number) => TipRow[];
}

/** 차트 안에서 그림이 들어가는 자리와, 값을 세로 자리로 바꾸는 셈. */
export interface Plot {
  width: number;
  height: number;
  left: number;
  right: number;
  top: number;
  bottom: number;
  innerWidth: number;
  innerHeight: number;
  scaleTop: number;
  ticks: number[];
  y: (value: number) => number;
}

const NICE_STEPS = [1, 2, 2.5, 5, 10];

/** 눈금이 읽기 좋은 수로 떨어지게 축을 잡는다. */
function niceScale(max: number, tickCount: number): { scaleTop: number; ticks: number[] } {
  if (!(max > 0)) return { scaleTop: 1, ticks: [0, 1] };
  const magnitude = 10 ** Math.floor(Math.log10(max / tickCount));
  const step = (NICE_STEPS.find((nice) => max / (nice * magnitude) <= tickCount) ?? 10) * magnitude;
  const scaleTop = Math.ceil(max / step) * step;
  const ticks: number[] = [];
  for (let value = 0; value <= scaleTop + 1e-9; value += step) ticks.push(Math.round(value));
  return { scaleTop, ticks };
}

export function makePlot(
  width: number, height: number, edge: { top: number; right: number; bottom: number }, max: number, tickCount: number,
): Plot {
  const left = 48;
  const innerHeight = height - edge.top - edge.bottom;
  const scale = niceScale(max, tickCount);
  return {
    width, height, left, ...edge, ...scale, innerHeight,
    innerWidth: width - left - edge.right,
    y: (value) => edge.top + innerHeight - (value / scale.scaleTop) * innerHeight,
  };
}

export function axisText(x: number, y: number, text: string, anchor = 'middle', className = 's-axis-t'): SVGTextElement {
  return makeSvg('text', { class: className, x, y, 'text-anchor': anchor }, text);
}

/** 가로 눈금선과 왼쪽 값. */
export function gridMarks(plot: Plot): SVGElement[] {
  return plot.ticks.flatMap((tick) => {
    const y = plot.y(tick);
    const stroke = tick === 0 ? 'var(--s-axis)' : 'var(--s-grid)';
    const line = makeSvg('line', { x1: plot.left, x2: plot.width - plot.right, y1: y, y2: y, stroke, 'stroke-width': 1 });
    return tick > 0 ? [line, axisText(plot.left - 6, y + 3.5, formatTick(tick), 'end')] : [line];
  });
}

export function polyline(points: string, color: string, width = 2): SVGPolylineElement {
  return makeSvg('polyline', {
    points, fill: 'none', stroke: color, 'stroke-width': width, 'stroke-linejoin': 'round', 'stroke-linecap': 'round',
  });
}

/** 선이 지나는 점. */
export const point = (x: number, y: number): string => `${x.toFixed(1)},${y.toFixed(1)}`;

/** 카드 모서리의 작은 추세선. 마지막 구간만 색으로 짚는다. */
export function sparkline(values: readonly number[], accent: string): SVGSVGElement {
  const [width, height, edge] = [92, 30, 3];
  const last = values.length - 1;
  const min = Math.min(...values);
  const span = Math.max(...values) - min || 1;
  const x = (index: number): number => edge + (index * (width - 2 * edge)) / last;
  const y = (value: number): number => height - edge - ((value - min) / span) * (height - 2 * edge);
  const points = values.map((value, index) => point(x(index), y(value)));
  const recent = makeSvg('polyline', {
    points: points.slice(-2).join(' '), fill: 'none', stroke: accent, 'stroke-width': 2, 'stroke-linecap': 'round',
  });
  const dot = makeSvg('circle', {
    cx: x(last), cy: y(values[last] ?? 0), r: 3, fill: accent, stroke: 'var(--s-surface)', 'stroke-width': 1.5,
  });
  return makeSvg('svg', { width, height, 'aria-hidden': 'true' },
    [polyline(points.join(' '), '#c3cad4', 1.5), recent, dot]);
}
