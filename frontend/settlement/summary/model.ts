/** 정산 집계 응답의 꼴과, 요약 · 분석 탭의 카드가 함께 쓰는 것. */

import { find, setHidden } from '../lib/dom';
import { sumOf } from '../lib/money';
import { rangeName } from '../shell/period';
import type { Period } from '../shell/period';
import type { Tooltip } from './tooltip';

export interface CountAmount {
  count?: number;
  amount?: number;
}

export interface LabeledAmount extends CountAmount {
  label: string;
}

export interface DepartmentAmount extends CountAmount {
  label?: string;
  department?: string;
}

export interface StageAmount extends CountAmount {
  stage?: string;
  label?: string;
}

export interface ForecastBucket {
  key: string;
  label: string;
  expected: number;
  actual: number;
  expected_count?: number;
  actual_count?: number;
}

export interface Forecast {
  expected_revenue?: number;
  actual_revenue?: number;
  expected_count?: number;
  actual_count?: number;
  expected_unpriced_count?: number;
  prev?: { expected_revenue?: number; actual_revenue?: number };
  buckets?: ForecastBucket[];
}

/** 판매 채널 한 칸. `naver_` 값은 그 칸에 이미 들어 있는 네이버 몫이다. */
export interface BrandChannel {
  channel?: string;
  label: string;
  actual_revenue?: number;
  expected_revenue?: number;
  actual_count?: number;
  expected_count?: number;
  naver_actual_revenue?: number;
  naver_expected_revenue?: number;
  naver_actual_count?: number;
  naver_expected_count?: number;
}

export interface SettlementStatus {
  issued_count?: number;
  pending_count?: number;
  cash_receipt_requested?: number;
  cash_receipt_issued?: number;
  as_billing_paid_count?: number;
  as_billing_paid_amount?: number;
  as_billing_free_count?: number;
  as_billing_undecided_count?: number;
  as_total_count?: number;
  deductions_by_department?: DepartmentAmount[];
}

export interface DateRange {
  date_from?: string;
  date_to?: string;
  prev_date_from?: string;
  prev_date_to?: string;
}

export interface KpiTotals {
  revenue?: number;
  completed_count?: number;
  avg_shipping_price?: number;
  collected_deposit?: number;
  collected_balance?: number;
  overpaid_total?: number;
  receivable_total?: number;
  receivable_count?: number;
}

export interface ManagerRevenue {
  manager: string;
  revenue?: number;
  count?: number;
}

/** 집계 주소가 돌려주는 한 벌. 요약 탭과 분석 탭이 함께 읽는다. */
export interface Aggregates {
  range?: DateRange;
  kpi?: KpiTotals;
  /** 앞 기간의 같은 합계. */
  prev_totals?: KpiTotals & { deduction_total?: number };
  forecast?: Forecast;
  buckets?: { revenue?: number; count?: number }[];
  prev_buckets?: { label: string; revenue?: number }[];
  brand_channels?: BrandChannel[];
  /** 볼 권한이 없는 직원에게는 서버가 이 칸을 아예 빼고 준다. */
  managers?: ManagerRevenue[];
  managers_total?: { revenue?: number; count?: number };
  settlement_status?: SettlementStatus;
  stages?: StageAmount[];
  aging?: LabeledAmount[];
  aging_unknown?: CountAmount;
  unknown_completion?: CountAmount;
}

/** 다시 그릴 때마다 넘기는 묶음. */
export interface Screen {
  root: HTMLElement;
  data: Aggregates;
  period: Period;
  tip: Tooltip;
}

/** 매출은 파랑, 아직 시공이 끝나지 않은 예상은 같은 파랑의 옅은 색, 앞 기간은 회색이다. */
export const REVENUE_COLOR = '#2a78d6';
export const PLAN_COLOR = '#bcd6f5';
export const PLAN_LINE_COLOR = '#6fa3e3';
export const PREVIOUS_COLOR = '#8a94a3';
/** 미수금과 차감처럼 줄어야 좋은 돈. */
export const OWED_COLOR = '#eb6834';
export const NAVER_COLOR = '#03c75a';
/** 미수금 경과 구간. 오래될수록 진하다. */
const AGING_COLORS = ['#f19979', '#eb6834', '#c74b12', '#9f3701', '#752600'];

/** 채널 색은 서버가 준 차례로 정한다. 회사마다 채널 이름이 달라도 색이 흔들리지 않는다. */
const CHANNEL_COLORS = ['#eb6834', '#2a78d6'];
const SPARE_CHANNEL_COLORS = ['#6b7280', '#7b4bd6', '#0f8a8a', '#b45309', '#8a3b6b'];

export function channelColor(index: number): string {
  return CHANNEL_COLORS[index] ?? SPARE_CHANNEL_COLORS[index % SPARE_CHANNEL_COLORS.length] ?? REVENUE_COLOR;
}

export function agingColor(index: number): string {
  return AGING_COLORS[index % AGING_COLORS.length] ?? REVENUE_COLOR;
}

/** 전체에서 차지하는 비중(%). 전체가 0 이면 0 이다. */
export function shareOf(value: number, total: number): number {
  return total > 0 ? (value / total) * 100 : 0;
}

/** 실제가 예상의 몇 % 인지 적는다. 예상이 없으면 "—" 다. */
export function rateText(actual: number, expected: number): string {
  return expected > 0 ? `${shareOf(actual, expected).toFixed(1)}%` : '—';
}

/** 이번 기간과 앞 기간을 부르는 이름. */
export function periodNames(range: DateRange = {}): { current: string; previous: string } {
  return {
    current: rangeName(range.date_from, range.date_to) || '이번 기간',
    previous: rangeName(range.prev_date_from, range.prev_date_to) || '이전 기간',
  };
}

/** 자료가 없을 때 보이는 안내를 켜고 끈다. */
export function showEmpty(root: HTMLElement, name: string, empty: boolean): void {
  setHidden(find(root, `[data-settlement-empty="${name}"]`), !empty);
}

/** 부서에 물린 차감의 합계. */
export function deductionTotal(data: Aggregates): number {
  return sumOf(data.settlement_status?.deductions_by_department, (row) => row.amount);
}
