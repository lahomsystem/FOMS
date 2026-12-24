/** 예상과 실제 매출의 추이. 요약 탭과 분석 탭이 자리만 바꿔 같은 차트를 그린다. */

import { find, make, setHidden, setText, tableHead, tableRow, uiZoom, withStyle } from '../lib/dom';
import { formatCount, formatMan, formatWon, sumOf, toMan } from '../lib/money';
import { dayName, isDay } from '../shell/period';
import type { Granularity } from '../shell/period';
import { drawColumnChart } from './column-chart';
import { drawLineChart } from './line-chart';
import {
  periodNames, PLAN_COLOR, PLAN_LINE_COLOR, PREVIOUS_COLOR, rateText, REVENUE_COLOR, showEmpty,
} from './model';
import type { ForecastBucket, Screen } from './model';
import type { TipRow } from './tooltip';

/** 차트 한 벌이 놓인 자리. */
export interface TrendPlace {
  chart: string;
  table: string;
  tableWrap: string;
  legend: string;
  subtitle: string;
  unknown: string;
  empty: string;
}

export const SUMMARY_TREND: TrendPlace = {
  chart: '#foms-settle-main-chart',
  table: '#foms-settle-main-table',
  tableWrap: '.s-card--main .s-tblv',
  legend: '#foms-settle-main-legend',
  subtitle: '[data-settlement-main-sub]',
  unknown: '[data-settlement-unknown-completion]',
  empty: 'buckets',
};

export const ANALYTICS_TREND: TrendPlace = {
  chart: '#foms-settle-an-main-chart',
  table: '#foms-settle-an-main-table',
  tableWrap: '#foms-settle-an-trend-card .s-tblv',
  legend: '#foms-settle-an-main-legend',
  subtitle: '[data-settlement-an-main-sub]',
  unknown: '[data-settlement-an-unknown-completion]',
  empty: 'an_buckets',
};

/** 막대가 이보다 많으면 이름을 드문드문 적고 막대 위 값을 뺀다. */
const DENSE_COUNT = 16;
const GRANULARITY_NAMES: Record<Granularity, string> = { day: '일별', week: '주별', month: '월별' };

interface Trend {
  screen: Screen;
  buckets: ForecastBucket[];
  previous: { label: string; revenue?: number }[];
  /** 만원으로 바꾼 값. */
  expected: number[];
  actual: number[];
  previousActual: number[];
  compare: boolean;
  names: { current: string; previous: string };
}

function readTrend(screen: Screen): Trend {
  const { data, period } = screen;
  const buckets = data.forecast?.buckets ?? [];
  const previous = data.prev_buckets ?? [];
  return {
    screen, buckets, previous,
    expected: buckets.map((bucket) => toMan(bucket.expected)),
    actual: buckets.map((bucket) => toMan(bucket.actual)),
    previousActual: previous.map((bucket) => toMan(bucket.revenue)),
    compare: period.compare && previous.length > 0,
    names: periodNames(data.range),
  };
}

/** 창 높이에 맞춘 차트 높이. 화면이 넓어져도 차트가 납작해지지 않게 한다. */
function chartHeight(): number {
  return Math.max(320, Math.min(460, Math.round((window.innerHeight / uiZoom()) * 0.38)));
}

function runningTotals(values: readonly number[]): number[] {
  let total = 0;
  return values.map((value) => (total += value));
}

/** 이름을 적을 간격. 날마다면 일곱 개쯤, 주 · 달이면 열 개쯤 남긴다. */
function labelStep(count: number, granularity: Granularity): number {
  return count > DENSE_COUNT ? Math.ceil(count / (granularity === 'day' ? 7 : 10)) : 1;
}

/** 아래 축에 적는 이름. 한 달 안에서 날마다 볼 때만 "1일" 로 줄인다. 여러 달이면 어느 달인지 읽혀야 한다. */
function axisLabel(trend: Trend, index: number): string {
  const label = trend.buckets[index]?.label ?? '';
  const { period, data: { range } } = trend.screen;
  const oneMonth = (range?.date_from ?? '').slice(0, 7) === (range?.date_to ?? '').slice(0, 7);
  const date = period.granularity === 'day' && oneMonth ? /^\d{1,2}\/(\d{1,2})$/.exec(label)?.[1] : undefined;
  return date ? `${Number(date)}일` : label;
}

function showsLabel(trend: Trend, index: number): boolean {
  const count = trend.buckets.length;
  return index % labelStep(count, trend.screen.period.granularity) === 0 || index === count - 1;
}

function tipTitle(trend: Trend, index: number): string {
  const bucket = trend.buckets[index];
  if (!bucket) return '';
  const daily = trend.screen.period.granularity === 'day' && isDay(bucket.key);
  return `${daily ? dayName(bucket.key) : bucket.label} · 시공일 기준`;
}

function columnTip(trend: Trend, index: number): TipRow[] {
  const bucket = trend.buckets[index];
  if (!bucket) return [];
  const rows: TipRow[] = [
    { color: PLAN_COLOR, value: formatMan(trend.expected[index] ?? 0), label: '예상' },
    { color: REVENUE_COLOR, value: formatMan(trend.actual[index] ?? 0), label: '실제' },
    { value: rateText(bucket.actual, bucket.expected), label: '달성률' },
    { value: `${formatCount(bucket.actual_count)} / ${formatCount(bucket.expected_count)}건`, label: '실제 / 예상 건수' },
  ];
  const previous = trend.previous[index];
  if (trend.compare && previous) {
    rows.push({
      color: PREVIOUS_COLOR, value: formatMan(trend.previousActual[index] ?? 0), label: `${previous.label} 실제`,
    });
  }
  return rows;
}

/** 예상 막대 안에 실제 막대를 겹친다. 둘의 차이가 아직 시공이 끝나지 않은 매출이다. */
function drawColumns(trend: Trend, host: HTMLElement): void {
  const { screen, buckets, compare } = trend;
  const dense = buckets.length > DENSE_COUNT;
  drawColumnChart(host, screen.tip, {
    height: chartHeight(), captions: !dense, zeroStub: true, overlay: true,
    name: `예상 · 실제 매출 ${GRANULARITY_NAMES[screen.period.granularity]}${compare ? ' — 라인은 이전 기간 실제' : ''}`,
    groups: buckets.map((bucket, index) => ({
      label: showsLabel(trend, index) ? axisLabel(trend, index) : '',
      bars: [
        {
          color: PLAN_COLOR, value: trend.expected[index] ?? 0,
          caption: !dense && bucket.expected > 0 ? rateText(bucket.actual, bucket.expected) : '',
        },
        { color: REVENUE_COLOR, value: trend.actual[index] ?? 0 },
      ],
    })),
    line: compare ? { color: PREVIOUS_COLOR, values: trend.previousActual } : undefined,
    tipTitle: (index) => tipTitle(trend, index),
    tipRows: (index) => columnTip(trend, index),
  });
}

function drawCumulative(trend: Trend, host: HTMLElement): void {
  const expected = runningTotals(trend.expected);
  const actual = runningTotals(trend.actual);
  const previous = trend.compare ? runningTotals(trend.previousActual) : [];
  drawLineChart(host, trend.screen.tip, {
    height: chartHeight(),
    name: `누적 예상 · 실제 매출${trend.compare ? ' — 이전 기간 실제와 비교' : ''}`,
    series: [
      ...(trend.compare ? [{ color: PREVIOUS_COLOR, values: previous }] : []),
      { color: PLAN_LINE_COLOR, values: expected, dash: true },
      { color: REVENUE_COLOR, values: actual, endDot: true, area: true },
    ],
    label: (index) => axisLabel(trend, index),
    showsLabel: (index, count) => (
      index % labelStep(trend.buckets.length, 'day') === 0 || index === count - 1),
    tipTitle: (index) => `${tipTitle(trend, index)} · 누적`,
    tipRows: (index) => {
      const before = previous[index];
      return [
        { color: PLAN_LINE_COLOR, value: formatMan(expected[index] ?? NaN), label: '예상 누적' },
        { color: REVENUE_COLOR, value: formatMan(actual[index] ?? NaN), label: '실제 누적' },
        ...(before === undefined ? [] : [{ color: PREVIOUS_COLOR, value: formatMan(before), label: '이전 실제 누적' }]),
      ];
    },
  });
}

function legendItem(color: string, label: string, keyClass: string): HTMLElement {
  return make('span', 's-lg', [withStyle(make('i', keyClass), { background: color }), label]);
}

/** 범례의 표시는 차트에 그린 모양을 따른다. 막대면 네모, 선이면 선이다. */
function drawLegend(trend: Trend, host: HTMLElement | null, cumulative: boolean): void {
  const keyClass = cumulative ? 's-lg-line' : 's-lg-rect';
  host?.replaceChildren(
    legendItem(cumulative ? PLAN_LINE_COLOR : PLAN_COLOR, '예상', keyClass),
    legendItem(REVENUE_COLOR, '실제', keyClass),
    ...(trend.compare ? [legendItem(PREVIOUS_COLOR, `${trend.names.previous} 실제`, 's-lg-line')] : []),
  );
}

function subtitle(trend: Trend, cumulative: boolean): string {
  const { compare, names } = trend;
  if (cumulative) {
    return `${names.current} 누적${compare ? ` vs ${names.previous} 실제 누적` : ''} · 시공일 기준`;
  }
  const head = `${names.current} ${GRANULARITY_NAMES[trend.screen.period.granularity]}`;
  return compare ? `${head}(막대) vs ${names.previous} 실제(라인) · 시공일 기준` : `${head} · 시공일 기준 · 출고가`;
}

function fillTable(trend: Trend, table: HTMLElement | null): void {
  const { buckets, previous, compare } = trend;
  const man = (won: number | undefined): string => toMan(won).toLocaleString('ko-KR');
  const titles = ['구간', '예상 (만원)', '실제 (만원)', '달성률', '건수 (실제/예상)', ...(compare ? ['이전 실제 (만원)'] : [])];
  const rows = buckets.map((bucket, index) => {
    const before = previous[index];
    return tableRow([
      bucket.label, man(bucket.expected), man(bucket.actual), rateText(bucket.actual, bucket.expected),
      `${formatCount(bucket.actual_count)} / ${formatCount(bucket.expected_count)}`,
      ...(compare ? [before ? man(before.revenue) : '—'] : []),
    ]);
  });
  table?.replaceChildren(tableHead(titles), make('tbody', '', rows));
}

export function renderTrend(screen: Screen, place: TrendPlace): void {
  const host = find(screen.root, place.chart);
  if (!host) return;
  const trend = readTrend(screen);
  const legend = find(screen.root, place.legend);
  const note = find(screen.root, place.subtitle);
  const empty = sumOf(trend.buckets, (bucket) => bucket.expected_count) === 0
    && sumOf(trend.buckets, (bucket) => bucket.expected) === 0;
  showEmpty(screen.root, place.empty, empty);
  setHidden(find(screen.root, place.tableWrap), empty);
  if (empty) {
    host.replaceChildren();
    legend?.replaceChildren();
    setText(note, '시공일 기준 · 이 기간에 시공일이 잡힌 주문이 없습니다');
    return;
  }
  const cumulative = screen.period.granularity === 'day' && screen.period.cumulative;
  setText(note, subtitle(trend, cumulative));
  drawLegend(trend, legend, cumulative);
  if (cumulative) drawCumulative(trend, host);
  else drawColumns(trend, host);
  fillTable(trend, find(screen.root, place.table));
}

/** 완료일이 없어 어느 구간에도 들지 못한 주문을 차트 아래에 밝힌다. */
export function renderUnknownCompletion({ root, data }: Screen, place: TrendPlace): void {
  const note = find(root, place.unknown);
  const { count = 0, amount } = data.unknown_completion ?? {};
  setHidden(note, count === 0);
  if (count === 0) return;
  setText(note, `완료일 미상 ${formatCount(count)}건 · ${formatWon(amount)}`
    + ' — 완료일이 없어 어느 기간 버킷에도 들어가지 않습니다(위 매출 합계에서 제외).');
}
