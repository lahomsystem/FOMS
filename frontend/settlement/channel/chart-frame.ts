/** 네이버 정산 차트가 함께 쓰는 바탕. 취소와 환급이 음수로 오므로 0 선을 사이에 두고 위아래로 그린다. */

import { makeSvg, uiZoom } from '../lib/dom';
import { point, polyline } from '../summary/chart-axis';
import { tickText } from './text';
import type { Tip, TipLine } from './tooltip';

const NICE_STEPS = [1, 2, 2.5, 5, 10];
const UP_TICKS = 4;
const DOWN_TICKS = 2;

interface Edge {
  top: number;
  right: number;
  bottom: number;
  left: number;
}

interface Axis {
  top: number;
  ticks: number[];
}

export interface Frame {
  width: number;
  height: number;
  edge: Edge;
  /** 묶음 하나가 차지하는 폭. */
  band: number;
  innerHeight: number;
  up: Axis;
  down: Axis;
  y: (value: number) => number;
  center: (index: number) => number;
}

/** 차트 높이. 창 높이를 따라가되 너무 납작하거나 길어지지 않게 한다. */
export function chartHeight(): number {
  return Math.max(280, Math.min(400, Math.round((window.innerHeight / uiZoom()) * 0.32)));
}

/** 0 부터 `max` 까지를 읽기 좋은 수로 나눈다. */
function niceAxis(max: number, wanted: number): Axis {
  if (!(max > 0)) return { top: 0, ticks: [0] };
  const unit = 10 ** Math.floor(Math.log10(max / wanted));
  const step = unit * (NICE_STEPS.find((nice) => max / (nice * unit) <= wanted) ?? 10);
  const count = Math.ceil(max / step);
  return { top: count * step, ticks: Array.from({ length: count + 1 }, (_, index) => Math.round(index * step)) };
}

/** 그릴 자리를 잡는다. 폭이 없거나 모든 값이 0 이면 그릴 수 없어 null 이다. */
export function makeFrame(
  width: number, height: number, edge: Edge, count: number, reach: { up: number; down: number },
): Frame | null {
  const innerWidth = width - edge.left - edge.right;
  const innerHeight = height - edge.top - edge.bottom;
  const up = niceAxis(reach.up, UP_TICKS);
  const down = niceAxis(reach.down, DOWN_TICKS);
  const span = up.top + down.top;
  if (!count || innerWidth <= 0 || innerHeight <= 0 || span <= 0) return null;
  const band = innerWidth / count;
  const zero = edge.top + innerHeight * (up.top / span);
  return {
    width, height, edge, band, innerHeight, up, down,
    y: (value) => zero - (value / span) * innerHeight,
    center: (index) => edge.left + index * band + band / 2,
  };
}

/** 가로 눈금선과 왼쪽 금액. */
function gridMarks(frame: Frame): SVGElement[] {
  const below = frame.down.ticks.filter((tick) => tick > 0).map((tick) => -tick);
  return [...frame.up.ticks, ...below].flatMap((tick) => {
    const y = frame.y(tick);
    return [
      makeSvg('line', {
        x1: frame.edge.left, x2: frame.width - frame.edge.right, y1: y.toFixed(1), y2: y.toFixed(1),
        stroke: tick === 0 ? 'var(--s-axis)' : 'var(--s-grid)', 'stroke-width': 1,
      }),
      label(frame.edge.left - 6, (y + 3.5).toFixed(1), tickText(tick), 'end'),
    ];
  });
}

/** 축에 적는 글자. */
export function label(
  x: number | string, y: number | string, text: string | SVGElement[], anchor = 'middle', className = 's-ch-axis-t',
): SVGTextElement {
  return makeSvg('text', { class: className, x, y, 'text-anchor': anchor }, text);
}

/** 윗모서리만 둥근 막대. */
export function roundTopBar(
  x: number, y: number, width: number, height: number, radius: number, color: string,
): SVGPathElement {
  const corner = Math.min(radius, width / 2, height);
  const path = [
    `M${x},${y + height}`, `L${x},${y + corner}`, `Q${x},${y} ${x + corner},${y}`, `L${x + width - corner},${y}`,
    `Q${x + width},${y} ${x + width},${y + corner}`, `L${x + width},${y + height}`, 'Z',
  ];
  return makeSvg('path', { d: path.join(' '), fill: color });
}

export interface TipText {
  title: (index: number) => string;
  lines: (index: number) => TipLine[];
}

/** 묶음 하나를 마우스와 키보드로 짚는 투명한 자리. 짚으면 막대가 도드라지고 말풍선이 뜬다. */
function hitArea(frame: Frame, group: SVGElement, index: number, tip: Tip, text: TipText): SVGRectElement {
  const hit = makeSvg('rect', {
    class: 's-ch-ghit', x: (frame.edge.left + index * frame.band).toFixed(1), y: frame.edge.top,
    width: frame.band.toFixed(1), height: frame.innerHeight, fill: 'transparent', tabindex: 0,
  });
  const enter = (x: number, y: number): void => {
    group.classList.add('s-ch-on');
    tip.show(x, y, text.title(index), text.lines(index));
  };
  const leave = (): void => {
    group.classList.remove('s-ch-on');
    tip.hide();
  };
  hit.addEventListener('pointermove', (event) => enter(event.clientX, event.clientY));
  hit.addEventListener('focus', () => {
    const { left, top, width } = hit.getBoundingClientRect();
    enter(left + width / 2, top + 30);
  });
  for (const gone of ['pointerleave', 'blur']) hit.addEventListener(gone, leave);
  return hit;
}

/** 눈금 위에 그림을 얹고, 묶음마다 짚는 자리를 맨 위에 덮는다. */
export function chartSvg(
  frame: Frame, name: string, marks: readonly SVGElement[], groups: readonly SVGElement[], tip: Tip, text: TipText,
): SVGSVGElement {
  const hits = groups.map((group, index) => hitArea(frame, group, index, tip, text));
  return makeSvg('svg', { width: frame.width, height: frame.height, role: 'img', 'aria-label': name },
    [...gridMarks(frame), ...marks, ...hits]);
}

/** 숫자 카드 모서리의 작은 추세선. 마지막 구간만 색으로 짚는다. 값이 둘은 있어야 그린다. */
export function miniTrend(values: readonly number[], accent: string): SVGSVGElement {
  const low = Math.min(...values);
  const span = Math.max(...values) - low || 1;
  const spots = values.map((value, index) => (
    point(3 + (index * 86) / (values.length - 1), 27 - ((value - low) / span) * 24)
  ));
  const [cx = '', cy = ''] = (spots[spots.length - 1] ?? '').split(',');
  return makeSvg('svg', { width: 92, height: 30, 'aria-hidden': 'true' }, [
    polyline(spots.join(' '), '#c3cad4', 1.5),
    makeSvg('polyline', {
      points: spots.slice(-2).join(' '), fill: 'none', stroke: accent, 'stroke-width': 2, 'stroke-linecap': 'round',
    }),
    makeSvg('circle', { cx, cy, r: 3, fill: accent, stroke: 'var(--s-surface)', 'stroke-width': 1.5 }),
  ]);
}
