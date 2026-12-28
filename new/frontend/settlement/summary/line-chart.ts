/** 선 차트. 마우스나 화살표 키로 자리를 고르면 세로선과 말풍선이 따라온다. */

import { point, polyline } from '../lib/chart';
import { fill, makeSvg } from '../lib/dom';
import { axisText, gridMarks, makePlot } from './chart-axis';
import type { ChartOptions, Plot } from './chart-axis';
import type { Tooltip } from './tooltip';

export interface LineSeries {
  values: number[];
  color: string;
  area?: boolean;
  dash?: boolean;
  endDot?: boolean;
}

export interface LineChartOptions extends ChartOptions {
  series: LineSeries[];
  /** 아래 축에 이름을 적을 자리인지 정한다. */
  showsLabel: (index: number, count: number) => boolean;
  label: (index: number) => string;
}

function seriesMarks(series: LineSeries, plot: Plot, x: (index: number) => number): SVGElement[] {
  const { values, color } = series;
  const last = values.length - 1;
  if (last < 0) return [];
  const points = values.map((value, index) => point(x(index), plot.y(value)));
  const marks: SVGElement[] = [];
  if (series.area) {
    const path = `M${x(0)},${plot.y(values[0] ?? 0)} L${points.join(' L')}`
      + ` L${x(last)},${plot.y(0)} L${x(0)},${plot.y(0)} Z`;
    marks.push(makeSvg('path', { d: path, fill: color, opacity: 0.1 }));
  }
  const line = polyline(points.join(' '), color);
  if (series.dash) line.setAttribute('stroke-dasharray', '6 5');
  marks.push(line);
  if (series.endDot) {
    marks.push(makeSvg('circle', {
      cx: x(last), cy: plot.y(values[last] ?? 0), r: 4.5, fill: color, stroke: 'var(--s-surface)', 'stroke-width': 2,
    }));
  }
  return marks;
}

/** 마우스나 화살표 키로 자리를 고르면 세로선과 말풍선을 보인다. */
function trackPoints(
  svg: SVGSVGElement, hit: SVGElement, cross: SVGElement, plot: Plot, count: number,
  x: (index: number) => number, tip: Tooltip, options: LineChartOptions,
): void {
  let focused = count - 1;
  const show = (index: number, clientX: number, clientY: number): void => {
    cross.setAttribute('x1', String(x(index)));
    cross.setAttribute('x2', String(x(index)));
    cross.setAttribute('visibility', 'visible');
    tip.show(clientX, clientY, options.tipTitle(index), options.tipRows(index));
  };
  const showFocused = (): void => {
    const box = svg.getBoundingClientRect();
    show(focused, box.left + x(focused), box.top + plot.top + 40);
  };
  const hide = (): void => {
    cross.setAttribute('visibility', 'hidden');
    tip.hide();
  };
  hit.addEventListener('pointermove', (event) => {
    const step = count === 1 ? plot.innerWidth : plot.innerWidth / (count - 1);
    const index = Math.round((event.clientX - svg.getBoundingClientRect().left - plot.left) / step);
    show(Math.max(0, Math.min(count - 1, index)), event.clientX, event.clientY);
  });
  hit.addEventListener('pointerleave', hide);
  hit.addEventListener('focus', showFocused);
  hit.addEventListener('blur', hide);
  hit.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowLeft') focused = Math.max(0, focused - 1);
    else if (event.key === 'ArrowRight') focused = Math.min(count - 1, focused + 1);
    else return;
    event.preventDefault();
    showFocused();
  });
}

export function drawLineChart(host: HTMLElement, tip: Tooltip, options: LineChartOptions): void {
  const { series } = options;
  const count = Math.max(...series.map(({ values }) => values.length));
  const max = Math.max(0, ...series.flatMap(({ values }) => values));
  const plot = makePlot(host.clientWidth || 640, options.height, { top: 16, right: 16, bottom: 28 }, max, 5);
  if (count < 1 || plot.innerWidth <= 0) {
    fill(host);
    return;
  }
  const { width, height, left, top, innerWidth, innerHeight } = plot;
  const x = (index: number): number => left + (count === 1 ? innerWidth / 2 : (index * innerWidth) / (count - 1));
  const labels = Array.from({ length: count }, (_, index) => index)
    .filter((index) => options.showsLabel(index, count))
    .map((index) => axisText(x(index), height - 8, options.label(index)));
  const cross = makeSvg('line', {
    class: 's-cross', x1: 0, x2: 0, y1: top, y2: top + innerHeight, stroke: '#b9c4d4', 'stroke-width': 1, visibility: 'hidden',
  });
  const hit = makeSvg('rect', {
    class: 's-hit', x: left, y: top, width: innerWidth, height: innerHeight, fill: 'transparent', tabindex: 0,
    'aria-label': '차트 값 탐색 — 좌우 화살표 키',
  });
  const marks = series.flatMap((one) => seriesMarks(one, plot, x));
  const svg = makeSvg('svg', { width, height, role: 'img', 'aria-label': options.name },
    [...gridMarks(plot), ...labels, ...marks, cross, hit]);
  fill(host, svg);
  trackPoints(svg, hit, cross, plot, count, x, tip, options);
}
