/** 요약 · 분석 카드가 함께 쓰는 작은 부품. 폭과 색은 CSS 변수로 넘기고 꾸밈은 CSS 가 맡는다. */

import { find, make, setHidden, withStyle } from '../lib/dom';
import { formatCount, formatMan, formatWonAsMan, toMan } from '../lib/money';
import { REVENUE_COLOR } from './model';
import type { TipRow, Tooltip } from './tooltip';

/** 금액이 클수록 진한 파랑 네 칸. */
const RAMP_COLORS = ['#86b6ef', '#5598e7', '#2a78d6', '#104281'] as const;
const RAMP_SHARES = [0.25, 0.5, 0.75] as const;

/** 가장 긴 막대도 값 글자와 붙지 않게 남기는 폭(%). */
const LONGEST_BAR = 92;

export interface BarItem {
  label: string;
  amount: number;
  count: number;
  color: string;
  tipTitle: string;
  tipRows: TipRow[];
}

/** 색이 바뀌는 금액(만원) 셋. */
type RampEdges = readonly [number, number, number];

export interface Ramp {
  colorOf: (won: number | undefined) => string;
  edges: RampEdges | null;
}

/** 마우스를 올리면 풍선말을 띄우고, 벗어나면 감춘다. */
export function onHover(node: HTMLElement, tip: Tooltip, title: string, rows: readonly TipRow[]): void {
  node.addEventListener('pointermove', (event) => tip.show(event.clientX, event.clientY, title, rows));
  node.addEventListener('pointerleave', () => tip.hide());
}

/** 한 건에 얼마꼴인지. 건수가 없으면 0 이다. */
export function averageOf(amount = 0, count = 0): number {
  return count ? Math.round(amount / count) : 0;
}

/** 비율을 채운 가로줄. `label` 을 주면 화면 읽기 프로그램이 그림 대신 읽는다. */
export function meter(percent: number, label = '', className = 's-meter'): HTMLElement {
  const width = `${Math.max(0, Math.min(100, percent)).toFixed(1)}%`;
  const track = make('div', className, [withStyle(make('div', 's-meter-fill'), { '--s-meter-pct': width })]);
  if (label) {
    track.setAttribute('role', 'img');
    track.setAttribute('aria-label', `${label} ${percent.toFixed(1)}%`);
  }
  return track;
}

/** 글과 퍼센트를 위에 적고 아래에 가로줄을 둔다. */
export function meterRow(text: string, percent: number): HTMLElement {
  const value = make('span', '', [make('b', '', `${percent.toFixed(1)}%`)]);
  return make('div', 's-mrow', [make('div', 's-mlab', [make('span', '', text), value]), meter(percent, text)]);
}

/** 이름 · 값 · 덧붙임을 담은 작은 상자. */
export function statBox(
  label: string, value: string, unit: string, note: string, className = 's-dbox',
): HTMLElement {
  return make('div', className, [
    make('div', 's-dbox-label', label),
    make('div', 's-dbox-val', [value, make('i', '', unit)]),
    make('div', 's-dbox-sub', note),
  ]);
}

/** "4,411만 · 12건" */
export function amountAndCount(className: string, amount: number | undefined, count: number | undefined): HTMLElement {
  return make('span', className, [`${formatWonAsMan(amount)} `, make('span', '', `· ${formatCount(count)}건`)]);
}

/** 가로 막대 한 줄씩. 폭이 퍼센트라 감춰진 탭에서 그려도 눌리지 않는다. */
export function drawBars(host: HTMLElement | null, tip: Tooltip, items: readonly BarItem[]): void {
  const longest = Math.max(0, ...items.map((item) => item.amount));
  host?.replaceChildren(...items.map((item) => {
    const ratio = longest > 0 ? item.amount / longest : 0;
    const bar = withStyle(make('div', 's-bbar'), {
      '--s-bar-pct': `${(ratio * LONGEST_BAR).toFixed(2)}%`, '--s-bar-color': item.color,
    });
    const row = make('div', 's-brow', [
      make('span', 's-blab', item.label),
      make('div', 's-btrack', [bar]),
      amountAndCount('s-bval', item.amount, item.count),
    ]);
    onHover(row, tip, item.tipTitle, item.tipRows);
    return row;
  }));
}

/** 가장 큰 금액을 넷으로 나눠 색을 정한다. 기간에 따라 금액이 크게 달라져 경계를 못 박지 않는다. */
export function makeRamp(amounts: readonly (number | undefined)[]): Ramp {
  const largest = Math.max(0, ...amounts.map(toMan));
  if (largest <= 0) return { edges: null, colorOf: () => REVENUE_COLOR };
  const [low, middle, high] = RAMP_SHARES;
  const edges: RampEdges = [
    Math.round(largest * low), Math.round(largest * middle), Math.round(largest * high),
  ];
  return {
    edges,
    colorOf(won) {
      const step = edges.findIndex((edge) => toMan(won) < edge);
      return RAMP_COLORS[step] ?? RAMP_COLORS[3];
    },
  };
}

/** 색과 글이 같은 경계에서 나오게 범례를 만든다. 나눌 금액이 없으면 비운다. */
export function drawRampLegend(host: HTMLElement | null, edges: RampEdges | null): void {
  const [low, middle, high] = (edges ?? [0, 0, 0]).map(formatMan);
  const labels = edges ? [`${low} 미만`, `${low}~${middle}`, `${middle}~${high}`, `${high} 이상`] : [];
  host?.replaceChildren(...labels.map((label, index) => {
    const key = withStyle(make('i', 's-lg-rect'), { '--s-lg-color': RAMP_COLORS[index] ?? REVENUE_COLOR });
    return make('span', 's-lg', [key, label]);
  }));
}

/** 글 한 줄을 보인다. `text` 가 비면 그 줄을 감춘다. */
export function showNote(root: HTMLElement, selector: string, text: string): void {
  const note = find(root, selector);
  setHidden(note, !text);
  if (note && text) note.textContent = text;
}
