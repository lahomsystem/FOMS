/** 여러 금액을 한 막대에 쌓고 앞 기간을 점선으로 겹친 차트. 음수는 0 선 아래로 쌓는다. */

import { fill, makeSvg } from '../lib/dom';
import { point, polyline } from '../summary/chart-axis';
import { chartHeight, chartSvg, label, makeFrame, roundTopBar } from './chart-frame';
import type { Frame, TipText } from './chart-frame';
import type { Tip } from './tooltip';

export interface Layer {
  value: number;
  color: string;
}

export interface StackGroup {
  name: string;
  layers: Layer[];
}

export interface StackChart {
  name: string;
  groups: StackGroup[];
  /** 앞 기간의 값. 막대와 같은 축에 선으로 그린다. */
  line: { color: string; values: number[] };
  tip: TipText;
}

const EDGE = { top: 18, right: 12, bottom: 30, left: 56 };
/** 비교 선이 막대보다 커도 축은 막대의 이 배수까지만 늘린다. 더 늘리면 막대가 모두 납작해진다. */
const LINE_HEADROOM = 1.5;
/** 날 이름을 이보다 많이 적으면 글자가 겹친다. */
const MOST_NAMES = 12;

/** 한쪽 방향으로 축이 닿을 곳. 막대가 하나도 없을 때만 비교 선이 축을 정한다. */
function reachOf(bars: number, line: number): number {
  return bars > 0 ? Math.max(bars, Math.min(line, bars * LINE_HEADROOM)) : Math.max(0, line);
}

function sumWhere(layers: readonly Layer[], sign: 1 | -1): number {
  return layers.reduce((total, { value }) => total + Math.max(0, value * sign), 0);
}

function reach({ groups, line }: StackChart): { up: number; down: number } {
  const longest = (sign: 1 | -1): number => reachOf(
    Math.max(0, ...groups.map((group) => sumWhere(group.layers, sign))),
    line.values.length ? Math.max(...line.values.map((value) => value * sign)) : 0,
  );
  return { up: longest(1), down: longest(-1) };
}

/** 막대 하나에 쌓은 조각들. 맨 위 조각만 모서리를 둥글린다. */
function stackMarks(layers: readonly Layer[], x: number, width: number, frame: Frame): SVGElement[] {
  const shown = layers.filter(({ value }) => value !== 0);
  const highest = shown.filter(({ value }) => value > 0).pop();
  let up = 0;
  let down = 0;
  const marks = shown.map((layer) => {
    const from = layer.value > 0 ? up : down;
    const to = from + layer.value;
    if (layer.value > 0) up = to;
    else down = to;
    const top = frame.y(Math.max(from, to));
    const height = Math.max(1.5, Math.abs(frame.y(Math.min(from, to)) - top));
    if (layer === highest) return roundTopBar(x, top, width, height, 4, layer.color);
    return makeSvg('rect', { x, y: top.toFixed(1), width, height: height.toFixed(1), fill: layer.color });
  });
  if (marks.length) return marks;
  // 0원인 날도 바닥에 얇게 깔아, 정산이 없던 날이 통째로 사라지지 않게 한다.
  return [makeSvg('rect', { x, y: (frame.y(0) - 0.75).toFixed(1), width, height: 1.5, fill: 'var(--s-zero-bar)' })];
}

/** 축을 넘어간 값의 자리에 남기는 표시. */
function clipMark(x: number, top: number, color: string): SVGPathElement {
  const d = `M${(x - 4).toFixed(1)},${top + 5} L${x.toFixed(1)},${top} L${(x + 4).toFixed(1)},${top + 5} Z`;
  return makeSvg('path', { class: 's-ch-clip', d, fill: color },
    [makeSvg('title', {}, '축 위로 넘어간 구간입니다. 값은 툴팁에서 확인하세요.')]);
}

/** 앞 기간 비교 선. 축을 넘는 값은 끝에 붙이고, 넘어갔다는 표시를 남긴다. */
function lineMarks({ line, groups }: StackChart, frame: Frame): SVGElement[] {
  const values = line.values.slice(0, groups.length);
  if (!values.length) return [];
  const held = values.map((value) => Math.max(-frame.down.top, Math.min(value, frame.up.top)));
  const clipped = values.flatMap((value, index) => (
    value === held[index] ? [] : [clipMark(frame.center(index), frame.edge.top, line.color)]
  ));
  if (held.length < 2) return clipped;
  const path = polyline(held.map((value, index) => point(frame.center(index), frame.y(value))).join(' '), line.color);
  path.setAttribute('stroke-dasharray', '6 5');
  return [path, ...clipped];
}

export function drawStackChart(host: HTMLElement, tip: Tip, chart: StackChart): void {
  const { groups } = chart;
  const frame = makeFrame(host.clientWidth || 640, chartHeight(), EDGE, groups.length, reach(chart));
  if (!frame) {
    fill(host);
    return;
  }
  const width = Math.max(2, Math.min(26, frame.band * 0.62));
  const nameEvery = Math.max(1, Math.ceil(groups.length / MOST_NAMES));
  const bars = groups.map((group, index) => (
    makeSvg('g', { class: 's-ch-cgrp' }, stackMarks(group.layers, frame.center(index) - width / 2, width, frame))
  ));
  const marks = bars.flatMap((bar, index) => {
    const name = groups[index]?.name;
    if (!name || index % nameEvery) return [bar];
    return [bar, label(frame.center(index).toFixed(1), frame.height - 9, name)];
  });
  fill(host, chartSvg(frame, chart.name, [...marks, ...lineMarks(chart, frame)], bars, tip, chart.tip));
}
