/** 여러 금액을 한 막대에 쌓고 앞 기간을 점선으로 겹친 차트. 음수는 0 선 아래로 쌓는다. */

import { largestOnAxis, overflowMark, point, polyline, roundTopBar } from '../lib/chart';
import { fill, makeSvg } from '../lib/dom';
import { chartHeight, chartSvg, label, makeFrame } from './chart-frame';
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
/** 날 이름을 이보다 많이 적으면 글자가 겹친다. */
const MOST_NAMES = 12;

function sumWhere(layers: readonly Layer[], sign: 1 | -1): number {
  return layers.reduce((total, { value }) => total + Math.max(0, value * sign), 0);
}

function reach({ groups, line }: StackChart): { up: number; down: number } {
  const longest = (sign: 1 | -1): number => largestOnAxis(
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

/** 앞 기간 비교 선. 축을 넘는 값은 끝에 붙이고, 넘어갔다는 표시를 남긴다. */
function lineMarks({ line, groups }: StackChart, frame: Frame): SVGElement[] {
  const values = line.values.slice(0, groups.length);
  if (!values.length) return [];
  const held = values.map((value) => Math.max(-frame.down.top, Math.min(value, frame.up.top)));
  const clipped = values.flatMap((value, index) => (
    value === held[index] ? [] : [overflowMark(frame.center(index), frame.edge.top, line.color, 's-ch-clip')]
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
