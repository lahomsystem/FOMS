/** 차트가 함께 쓰는 셈과 그림 조각. */

import { makeSvg } from './dom';

const NICE_STEPS = [1, 2, 2.5, 5, 10];

/** 비교 선이 막대보다 커도 축은 막대의 이 배수까지만 늘린다. 더 늘리면 막대가 모두 납작해진다. */
const LINE_HEADROOM = 1.5;

export interface Axis {
  /** 축의 끝값. */
  top: number;
  ticks: number[];
}

/** 0 부터 `max` 까지를 읽기 좋은 수로 `wanted` 칸 안에서 나눈다. 나눌 것이 없으면 null 이다. */
export function niceAxis(max: number, wanted: number): Axis | null {
  if (!(max > 0)) return null;
  const unit = 10 ** Math.floor(Math.log10(max / wanted));
  const step = unit * (NICE_STEPS.find((nice) => max / (nice * unit) <= wanted) ?? 10);
  const count = Math.ceil(max / step);
  return { top: count * step, ticks: Array.from({ length: count + 1 }, (_, index) => Math.round(index * step)) };
}

/** 축에 담을 가장 큰 값. 막대가 하나도 없을 때만 비교 선이 축을 정한다. */
export function largestOnAxis(bars: number, line: number): number {
  return bars > 0 ? Math.max(bars, Math.min(line, bars * LINE_HEADROOM)) : Math.max(0, line);
}

/** 선이 지나는 점. */
export const point = (x: number, y: number): string => `${x.toFixed(1)},${y.toFixed(1)}`;

export function polyline(points: string, color: string, width = 2): SVGPolylineElement {
  return makeSvg('polyline', {
    points, fill: 'none', stroke: color, 'stroke-width': width, 'stroke-linejoin': 'round', 'stroke-linecap': 'round',
  });
}

/** 윗모서리만 둥근 막대. */
export function roundTopBar(
  x: number, y: number, width: number, height: number, radius: number, color: string,
): SVGPathElement {
  const corner = Math.min(radius, width / 2, height);
  const [right, bottom] = [x + width, y + height];
  const d = `M${x},${bottom} L${x},${y + corner} Q${x},${y} ${x + corner},${y}`
    + ` L${right - corner},${y} Q${right},${y} ${right},${y + corner} L${right},${bottom} Z`;
  return makeSvg('path', { d, fill: color });
}

/** 축을 넘어간 값의 자리에 남기는 세모 표시. */
export function overflowMark(x: number, top: number, color: string, className: string): SVGPathElement {
  const d = `M${(x - 4).toFixed(1)},${top + 5} L${x.toFixed(1)},${top} L${(x + 4).toFixed(1)},${top + 5} Z`;
  return makeSvg('path', { class: className, d, fill: color },
    [makeSvg('title', {}, '축 위로 넘어간 구간입니다. 값은 툴팁에서 확인하세요.')]);
}

/** 숫자 카드 모서리의 작은 추세선. 마지막 구간만 색으로 짚는다. 값이 둘은 있어야 그린다. */
export function trendLine(
  values: readonly number[], accent: string, dotAt: (place: number) => string,
): SVGSVGElement {
  const [width, height, edge] = [92, 30, 3];
  const last = values.length - 1;
  const low = Math.min(...values);
  const span = Math.max(...values) - low || 1;
  const x = (index: number): number => edge + (index * (width - 2 * edge)) / last;
  const y = (value: number): number => height - edge - ((value - low) / span) * (height - 2 * edge);
  const points = values.map((value, index) => point(x(index), y(value)));
  const recent = makeSvg('polyline', {
    points: points.slice(-2).join(' '), fill: 'none', stroke: accent, 'stroke-width': 2, 'stroke-linecap': 'round',
  });
  const dot = makeSvg('circle', {
    cx: dotAt(x(last)), cy: dotAt(y(values[last] ?? 0)), r: 3, fill: accent, stroke: 'var(--s-surface)', 'stroke-width': 1.5,
  });
  return makeSvg('svg', { width, height, 'aria-hidden': 'true' },
    [polyline(points.join(' '), '#c3cad4', 1.5), recent, dot]);
}
