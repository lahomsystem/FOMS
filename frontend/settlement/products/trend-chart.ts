/** 월별 추이의 작은 막대 차트 한 칸. */

import { makeSvg } from '../lib/dom';
import { monthKo, pctText, tick, wonUnit } from './format';
import type { TrendMode } from './model';
import type { Tip } from './tooltip';

export interface Point { month: string; expected: number; actual: number }

export interface Chart {
  label: string;
  points: readonly Point[];
  yMax: number;
  selected: readonly string[];
  mode: TrendMode;
  /** 진행 중인 달(YYYY-MM). */
  now: string;
  tip: Tip;
}

const HEIGHT = 150;
const PAD = { left: 38, right: 4, top: 8, bottom: 20 };
const PLOT_HEIGHT = HEIGHT - PAD.top - PAD.bottom;

interface Layout { width: number; slot: number; planWidth: number; realWidth: number }

/** 눈금 끝값을 읽기 좋은 수(1 · 2 · 2.5 · 5 · 10 의 배수)로 올린다. */
export function niceMax(value: number): number {
  if (value <= 0) return 1;
  const unit = 10 ** Math.floor(Math.log10(value));
  const times = value / unit;
  return (times <= 1 ? 1 : times <= 2 ? 2 : times <= 2.5 ? 2.5 : times <= 5 ? 5 : 10) * unit;
}

function layoutOf(host: HTMLElement, chart: Chart): Layout {
  // 숨은 탭에서는 폭이 0 이라 300 으로 그려 두고, 탭이 열릴 때 다시 그린다.
  const width = Math.max(240, host.clientWidth || 300);
  const slot = (width - PAD.left - PAD.right) / Math.max(1, chart.points.length);
  const planWidth = Math.max(4, Math.min(28, slot * 0.64));
  return { width, slot, planWidth, realWidth: chart.mode === 'both' ? Math.max(2, planWidth * 0.5) : planWidth };
}

function selectionBands(chart: Chart, { slot }: Layout): SVGElement[] {
  return chart.points.flatMap((point, index) => (chart.selected.includes(point.month)
    ? [makeSvg('rect', {
      x: PAD.left + slot * index, y: PAD.top - 4, width: slot, height: PLOT_HEIGHT + 4, class: 's-pr-sel-band',
    })]
    : []));
}

function gridLines(chart: Chart, { width }: Layout): SVGElement[] {
  return [0, 0.5, 1].flatMap((ratio) => {
    const y = PAD.top + PLOT_HEIGHT - PLOT_HEIGHT * ratio;
    const line = makeSvg('line', { x1: PAD.left, x2: width - PAD.right, y1: y, y2: y, class: ratio ? 's-pr-gl' : 's-pr-bl' });
    if (!ratio) return [line];
    const label = makeSvg('text', { x: PAD.left - 6, y: y + 4, 'text-anchor': 'end', class: 's-pr-ax' },
      tick(chart.yMax * ratio));
    return [line, label];
  });
}

function bar(centre: number, value: number, yMax: number, width: number, corner: number, cls: string): SVGElement {
  const height = Math.min(PLOT_HEIGHT, (PLOT_HEIGHT * value) / yMax);
  return makeSvg('rect', {
    x: centre - width / 2, y: PAD.top + PLOT_HEIGHT - height, width, height,
    rx: Math.min(corner, width / 2), class: cls,
  });
}

function monthLabel(chart: Chart, month: string, centre: number): SVGElement {
  const state = month === chart.now ? ' s-pr-ax--now' : chart.selected.includes(month) ? ' s-pr-ax--sel' : '';
  return makeSvg('text', { x: centre, y: HEIGHT - 5, 'text-anchor': 'middle', class: `s-pr-ax${state}` },
    `${Number(month.slice(5, 7))}월`);
}

/** 마우스를 올리거나 Tab 키로 옮겨 갈 수 있는 달 한 칸. */
function hitArea(chart: Chart, point: Point, centre: number, slot: number): SVGElement {
  const { month, expected, actual } = point;
  const area = makeSvg('rect', {
    x: centre - slot / 2, y: PAD.top, width: slot, height: PLOT_HEIGHT, class: 's-pr-hit', tabindex: 0,
  });
  area.setAttribute('aria-label', `${monthKo(month, true)} 예상 ${wonUnit(expected)}, 실제 ${wonUnit(actual)}`);
  chart.tip.bind(area, () => ({
    title: `${chart.label} · ${monthKo(month, true)}${month === chart.now ? ' (진행 중)' : ''}`,
    rows: [
      { color: 'var(--s-plan-edge)', label: '예상', value: wonUnit(expected) },
      { color: 'var(--s-accent)', label: '실제', value: wonUnit(actual) },
      { label: '달성률', value: pctText(actual, expected) },
    ],
  }));
  return area;
}

function monthColumn(chart: Chart, layout: Layout, point: Point, index: number): SVGElement[] {
  const { slot, planWidth, realWidth } = layout;
  const centre = PAD.left + slot * index + slot / 2;
  const nodes: SVGElement[] = [];
  if (chart.mode !== 'actual' && point.expected > 0) {
    nodes.push(bar(centre, point.expected, chart.yMax, planWidth, 3, 's-pr-bar-plan'));
  }
  if (chart.mode !== 'expected' && point.actual > 0) {
    nodes.push(bar(centre, point.actual, chart.yMax, realWidth, 2.5, 's-pr-bar-real'));
  }
  // 칸이 좁으면 달 이름을 하나 걸러 적되, 진행 중인 달은 늘 적는다.
  if (index % (slot < 26 ? 2 : 1) === 0 || point.month === chart.now) {
    nodes.push(monthLabel(chart, point.month, centre));
  }
  nodes.push(hitArea(chart, point, centre, slot));
  return nodes;
}

export function drawMini(host: HTMLElement, chart: Chart): void {
  const layout = layoutOf(host, chart);
  const svg = makeSvg('svg', {
    viewBox: `0 0 ${layout.width} ${HEIGHT}`, width: layout.width, height: HEIGHT,
    role: 'img', 'aria-label': `${chart.label} 월별 예상·실제 매출`,
  });
  svg.append(
    ...selectionBands(chart, layout),
    ...gridLines(chart, layout),
    ...chart.points.flatMap((point, index) => monthColumn(chart, layout, point, index)),
  );
  host.append(svg);
}
