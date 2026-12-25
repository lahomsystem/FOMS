/** 맨 위 숫자 카드. 요약 탭 석 장과 분석 탭 넉 장을 그린다. */

import { trendLine } from '../lib/chart';
import { fill, find, make, withStyle } from '../lib/dom';
import { formatCount, formatWon, formatWonAsMan, toMan } from '../lib/money';
import { deductionTotal, OWED_COLOR, periodNames, PLAN_LINE_COLOR, REVENUE_COLOR } from './model';
import type { Forecast, Screen } from './model';
import { meter } from './widgets';

interface Family {
  accent: string;
  tint: string;
}

const REVENUE: Family = { accent: REVENUE_COLOR, tint: '#f1f6fd' };
const PLAN: Family = { accent: PLAN_LINE_COLOR, tint: '#f5f9fe' };
const OWED: Family = { accent: OWED_COLOR, tint: '#fdf3ed' };
const COLLECTED: Family = { accent: '#1baf7a', tint: '#eefaf5' };
const VOLUME: Family = { accent: '#6b7280', tint: '#f4f6f8' };

/** 앞 기간과 견준 증감. */
interface Change {
  text: string;
  tone: string;
}

interface Kpi {
  key: string;
  label: string;
  value: string;
  unit: string;
  family: Family;
  change: Change | null;
  /** 견줄 앞 기간이 없을 때 증감 자리에 적는 글. */
  noChange: string;
  note: string;
  trend?: number[];
  /** 0~100 의 비율. 주면 값 아래에 가로줄을 그린다. */
  percent?: number;
}

/** 앞 기간 값이 0 이면 견줄 수 없다. 끝없이 늘었다는 거짓 숫자를 만들지 않으려고 null 을 준다. */
function changeOf(current = 0, previous = 0, lessIsBetter = false): Change | null {
  if (previous <= 0) return null;
  const percent = (current / previous - 1) * 100;
  const size = Math.abs(percent);
  const amount = `${percent >= 0 ? '+' : '−'}${size.toFixed(1)}%`;
  if (size < 0.05) return { text: `= ${amount}`, tone: 's-flat' };
  const good = percent > 0 !== lessIsBetter;
  return { text: `${percent > 0 ? '▲' : '▼'} ${amount}`, tone: good ? 's-good' : 's-bad' };
}

function changeLine({ change, noChange }: Kpi, versus: string): HTMLElement {
  if (!change) return make('div', 's-kpi-delta s-flat', noChange);
  return make('div', `s-kpi-delta ${change.tone}`, [change.text, make('span', '', versus)]);
}

function tile(kpi: Kpi, versus: string): HTMLElement {
  const { accent, tint } = kpi.family;
  const middle = make('div', 's-kpi-mid', [make('span', 's-kpi-value', [kpi.value, make('i', '', kpi.unit)])]);
  const trend = kpi.trend ?? [];
  if (trend.length > 1 && Math.max(...trend) > 0) {
    middle.append(make('span', 's-kpi-spark', [trendLine(trend, accent, String)]));
  }
  const node = make('div', 's-kpi s-fam', [make('div', 's-kpi-label', kpi.label), middle]);
  if (kpi.percent !== undefined) node.append(meter(kpi.percent, '', 's-meter s-kpi-meter'));
  node.append(changeLine(kpi, versus), make('div', 's-kpi-sub', kpi.note));
  node.setAttribute('data-settlement-kpi', kpi.key);
  return withStyle(node, { '--s-fam': accent, '--s-fam-tint': tint });
}

function drawTiles({ root, data }: Screen, selector: string, kpis: readonly Kpi[]): void {
  const versus = `vs ${periodNames(data.range).previous}`;
  fill(find(root, selector), ...kpis.map((kpi) => tile(kpi, versus)));
}

/** 출고가를 아직 못 매긴 주문은 건수에만 들어간다. 금액이 작아 보이는 까닭을 함께 적는다. */
function expectedKpi(forecast: Forecast): Kpi {
  const unpriced = forecast.expected_unpriced_count ?? 0;
  return {
    key: 'expected', label: '예상 매출', value: formatWonAsMan(forecast.expected_revenue), unit: '원', family: PLAN,
    change: changeOf(forecast.expected_revenue, forecast.prev?.expected_revenue),
    noChange: '비교 기간에 시공일 잡힌 주문 없음',
    note: `${formatCount(forecast.expected_count)}건 · 단계 무관, 시공일 기준`
      + (unpriced > 0 ? ` · 출고가 미산출 ${formatCount(unpriced)}건` : ''),
    trend: forecast.buckets?.map((bucket) => toMan(bucket.expected)),
  };
}

function actualKpi(forecast: Forecast): Kpi {
  return {
    key: 'actual', label: '실제 매출', value: formatWonAsMan(forecast.actual_revenue), unit: '원', family: REVENUE,
    change: changeOf(forecast.actual_revenue, forecast.prev?.actual_revenue),
    noChange: '비교 기간에 시공완료 없음',
    note: `${formatCount(forecast.actual_count)}건 · 시공완료(완료 · AS접수 · AS완료)`,
    trend: forecast.buckets?.map((bucket) => toMan(bucket.actual)),
  };
}

/** 실제가 예상의 몇 % 인지. 예상이 없으면 셈할 수 없다. */
function rateOf(actual = 0, expected = 0): number | undefined {
  return expected > 0 ? (actual / expected) * 100 : undefined;
}

function rateKpi(forecast: Forecast, previousName: string): Kpi {
  const { expected_revenue: expected = 0, actual_revenue: actual = 0 } = forecast;
  const rate = rateOf(actual, expected);
  const previous = rateOf(forecast.prev?.actual_revenue, forecast.prev?.expected_revenue);
  const leftCount = Math.max(0, (forecast.expected_count ?? 0) - (forecast.actual_count ?? 0));
  return {
    key: 'rate', label: '달성률', value: rate === undefined ? '—' : rate.toFixed(1),
    unit: rate === undefined ? '' : '%', family: COLLECTED, change: null,
    noChange: `남은 예상 ${formatWon(Math.max(0, expected - actual))} · ${formatCount(leftCount)}건`,
    note: `실제 ÷ 예상${previous === undefined ? '' : ` · ${previousName} ${previous.toFixed(1)}%`}`,
    percent: rate,
  };
}

export function renderSummaryKpis(screen: Screen): void {
  const forecast = screen.data.forecast ?? {};
  const { previous } = periodNames(screen.data.range);
  drawTiles(screen, '#foms-settle-kpis', [
    expectedKpi(forecast), actualKpi(forecast), rateKpi(forecast, previous),
  ]);
}

export function renderAnalyticsKpis(screen: Screen): void {
  const { data } = screen;
  const { kpi = {}, prev_totals: before = {}, buckets = [] } = data;
  const deduction = deductionTotal(data);
  drawTiles(screen, '#foms-settle-an-kpis', [
    {
      key: 'an-revenue', label: '실제 매출 (출고가 · 시공완료)', value: formatWonAsMan(kpi.revenue), unit: '원',
      family: REVENUE, change: changeOf(kpi.revenue, before.revenue), noChange: '비교 기준 기간에 매출 없음',
      note: `시공일 기준 · ${formatCount(kpi.completed_count)}건`,
      trend: buckets.map((bucket) => toMan(bucket.revenue)),
    },
    {
      key: 'an-completed', label: '완료 건수', value: formatCount(kpi.completed_count), unit: '건',
      family: VOLUME, change: changeOf(kpi.completed_count, before.completed_count),
      noChange: '비교 기준 기간에 완료 건 없음', note: `이전 구간 ${formatCount(before.completed_count)}건`,
      trend: buckets.map((bucket) => bucket.count ?? 0),
    },
    {
      key: 'an-avg', label: '평균 출고가', value: formatWonAsMan(kpi.avg_shipping_price), unit: '원',
      family: REVENUE, change: changeOf(kpi.avg_shipping_price, before.avg_shipping_price),
      noChange: '비교 기준 기간에 완료 건 없음', note: `이전 구간 ${formatWon(before.avg_shipping_price)}`,
    },
    {
      key: 'an-deduction', label: '부서 차감 합계', value: formatWonAsMan(deduction), unit: '원',
      family: OWED, change: changeOf(deduction, before.deduction_total, true),
      noChange: '이전 구간에 차감 기록 없음', note: '기간 완료 건에 기록된 귀속 차감',
    },
  ]);
}
