/** 요약 · 분석 탭의 차트가 함께 쓰는 축. 폭에 맞춰 그리므로 폭이 바뀌면 다시 그려야 한다. */

import { niceAxis } from '../lib/chart';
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

/** 그릴 값이 없을 때의 축. */
const EMPTY_AXIS = { top: 1, ticks: [0, 1] };

export function makePlot(
  width: number, height: number, edge: { top: number; right: number; bottom: number }, max: number, tickCount: number,
): Plot {
  const left = 48;
  const innerHeight = height - edge.top - edge.bottom;
  const { top: scaleTop, ticks } = niceAxis(max, tickCount) ?? EMPTY_AXIS;
  return {
    width, height, left, ...edge, scaleTop, ticks, innerHeight,
    innerWidth: width - left - edge.right,
    y: (value) => edge.top + innerHeight - (value / scaleTop) * innerHeight,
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
