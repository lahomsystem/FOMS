/** 막대 차트. 묶음마다 폭 전체가 마우스와 키보드로 짚는 자리다. */

import { makeSvg } from '../lib/dom';
import { axisText, gridMarks, makePlot, point, polyline } from './chart-axis';
import type { ChartOptions, Plot } from './chart-axis';
import type { Tooltip } from './tooltip';

export interface Bar {
  value: number;
  color: string;
  /** 막대 위에 적는 값. */
  caption?: string;
}

export interface ColumnGroup {
  bars: Bar[];
  label?: string;
  /** 이름 아래 둘째 줄. */
  subLabel?: string;
}

interface CompareLine {
  color: string;
  values: number[];
}

export interface ColumnChartOptions extends ChartOptions {
  groups: ColumnGroup[];
  /** 막대 위에 값을 적을 자리를 비워 둔다. */
  captions?: boolean;
  twoLineLabels?: boolean;
  /** 막대를 같은 자리에 겹친다. 뒤 막대는 절반 폭으로 앞 막대 안에 들어간다. */
  overlay?: boolean;
  /** 0 인 날도 바닥에 얇은 막대를 깐다. 날마다 이어지는 차트에서 빈 날이 통째로 사라지지 않게 한다. */
  zeroStub?: boolean;
  /** 같은 축에 겹쳐 그리는 비교 선. */
  line?: CompareLine | undefined;
  tickCount?: number;
}

/** 비교 선이 막대보다 커도 축은 막대의 이 배수까지만 늘린다. 더 늘리면 막대가 모두 납작해진다. */
const LINE_HEADROOM = 1.5;

/** 윗모서리만 둥근 막대. */
function roundTopPath(x: number, y: number, width: number, height: number, radius: number): string {
  const r = Math.min(radius, width / 2, height);
  const [right, bottom] = [x + width, y + height];
  return `M${x},${bottom} L${x},${y + r} Q${x},${y} ${x + r},${y}`
    + ` L${right - r},${y} Q${right},${y} ${right},${y + r} L${right},${bottom} Z`;
}

/** 묶음 안 막대 하나의 왼쪽 자리와 폭. 칸이 좁아도 이웃 막대와 틈이 남게 한다. */
function barSpot(
  center: number, band: number, index: number, count: number, overlay: boolean,
): { x: number; width: number } {
  const inset = Math.min(12, band * 0.25);
  if (overlay) {
    const full = Math.max(1, Math.min(28, band - inset));
    const width = index > 0 ? Math.max(1, full * 0.5) : full;
    return { x: center - width / 2, width };
  }
  const width = Math.max(1, Math.min(24, (band - inset - (count - 1) * 2) / count));
  const total = count * width + (count - 1) * 2;
  return { x: center - total / 2 + index * (width + 2), width };
}

/** 막대 하나와 그 위의 값. 0 이 아니면 적어도 3px 은 보이게 하고, 0 은 정한 차트에서만 바닥에 깐다. */
function barMarks(
  bar: Bar, spot: { x: number; width: number }, plot: Plot, showStub: boolean,
): SVGElement[] {
  const floor = plot.top + plot.innerHeight;
  const height = bar.value > 0 ? Math.max(3, (bar.value / plot.scaleTop) * plot.innerHeight) : 0;
  const marks: SVGElement[] = [];
  if (height > 0) {
    marks.push(makeSvg('path', { d: roundTopPath(spot.x, floor - height, spot.width, height, 4), fill: bar.color }));
  } else if (showStub) {
    marks.push(makeSvg('path', { d: roundTopPath(spot.x, floor - 1.5, spot.width, 1.5, 0), fill: 'var(--s-zero-bar)' }));
  }
  if (bar.caption) {
    marks.push(axisText(spot.x + spot.width / 2, floor - height - 6, bar.caption, 'middle', 's-cap-t'));
  }
  return marks;
}

function groupMark(group: ColumnGroup, center: number, band: number, plot: Plot, options: ColumnChartOptions): SVGGElement {
  const overlay = options.overlay ?? false;
  const marks = group.bars.flatMap((bar, index) => barMarks(
    bar, barSpot(center, band, index, group.bars.length, overlay), plot,
    Boolean(options.zeroStub) && !(overlay && index > 0),
  ));
  if (group.label) marks.push(axisText(center, plot.height - (options.twoLineLabels ? 20 : 8), group.label));
  if (options.twoLineLabels && group.subLabel) {
    marks.push(axisText(center, plot.height - 7, group.subLabel, 'middle', 's-axis-sub'));
  }
  return makeSvg('g', { class: 's-cgrp' }, marks);
}

/** 비교 선. 축을 넘는 값은 맨 위에 붙이고, 넘어갔다는 표시를 남긴다. 풍선말은 본래 값을 보인다. */
function lineMarks(line: CompareLine, centers: readonly number[], plot: Plot): SVGElement[] {
  const values = line.values.slice(0, centers.length);
  const points = values.map((value, index) => point(centers[index] ?? 0, plot.y(Math.min(value, plot.scaleTop))));
  const marks: SVGElement[] = points.length > 1 ? [polyline(points.join(' '), line.color)] : [];
  values.forEach((value, index) => {
    if (value <= plot.scaleTop) return;
    const x = centers[index] ?? 0;
    const d = `M${(x - 4).toFixed(1)},${plot.top + 5} L${x.toFixed(1)},${plot.top} L${(x + 4).toFixed(1)},${plot.top + 5} Z`;
    const title = makeSvg('title', {}, '축 위로 넘어간 구간입니다. 값은 툴팁에서 확인하세요.');
    marks.push(makeSvg('path', { class: 's-clip-mark', d, fill: line.color }, [title]));
  });
  return marks;
}

/** 묶음 하나를 짚는 투명한 자리. 짚으면 막대가 도드라지고 풍선말이 뜬다. */
function hitArea(
  mark: SVGGElement, index: number, x: number, band: number, plot: Plot, tip: Tooltip, options: ColumnChartOptions,
): SVGRectElement {
  const hit = makeSvg('rect', {
    class: 's-ghit', x, y: plot.top, width: band, height: plot.innerHeight, fill: 'transparent', tabindex: 0,
  });
  const show = (clientX: number, clientY: number): void => {
    mark.classList.add('s-on');
    tip.show(clientX, clientY, options.tipTitle(index), options.tipRows(index));
  };
  const hide = (): void => {
    mark.classList.remove('s-on');
    tip.hide();
  };
  hit.addEventListener('pointermove', (event) => show(event.clientX, event.clientY));
  hit.addEventListener('pointerleave', hide);
  hit.addEventListener('focus', () => {
    const box = hit.getBoundingClientRect();
    show(box.left + box.width / 2, box.top + 30);
  });
  hit.addEventListener('blur', hide);
  return hit;
}

/** 축에 담을 가장 큰 값. 막대가 하나도 없을 때만 비교 선이 축을 정한다. */
function axisMax(options: ColumnChartOptions): number {
  const bars = Math.max(0, ...options.groups.flatMap((group) => group.bars.map((bar) => bar.value)));
  const line = options.line?.values.length ? Math.max(...options.line.values) : 0;
  return bars > 0 ? Math.max(bars, Math.min(line, bars * LINE_HEADROOM)) : line;
}

export function drawColumnChart(host: HTMLElement, tip: Tooltip, options: ColumnChartOptions): void {
  const { groups, line } = options;
  const edge = { top: options.captions ? 26 : 16, right: 10, bottom: options.twoLineLabels ? 40 : 28 };
  const plot = makePlot(host.clientWidth || 400, options.height, edge, axisMax(options), options.tickCount ?? 4);
  if (!groups.length || plot.innerWidth <= 0) {
    host.replaceChildren();
    return;
  }
  const band = plot.innerWidth / groups.length;
  const centers = groups.map((_, index) => plot.left + index * band + band / 2);
  const columns = groups.map((group, index) => groupMark(group, centers[index] ?? 0, band, plot, options));
  // 짚는 자리는 비교 선보다 위에 두어야 선 위에서도 막대가 잡힌다.
  const hits = columns.map((mark, index) => hitArea(mark, index, plot.left + index * band, band, plot, tip, options));
  host.replaceChildren(makeSvg('svg', {
    width: plot.width, height: plot.height, role: 'img', 'aria-label': options.name,
  }, [...gridMarks(plot), ...columns, ...(line ? lineMarks(line, centers, plot) : []), ...hits]));
}
