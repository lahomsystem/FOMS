/** 요약 탭의 기간 줄과 미수금 · 정산 현황 · 단계 카드. */

import { find, make, setText, withStyle } from '../lib/dom';
import { formatCount, formatTick, formatWon, formatWonAsMan, sumOf, toMan } from '../lib/money';
import { daysBetween, fullRangeName, isDay, loadedAtText } from '../shell/period';
import { drawColumnChart } from './column-chart';
import { agingColor, deductionTotal, REVENUE_COLOR, shareOf, showEmpty } from './model';
import type { DateRange, LabeledAmount, Screen, SettlementStatus, StageAmount } from './model';
import { amountAndCount, averageOf, meter, onHover, showNote } from './widgets';

/** 가장 긴 막대가 차지하는 폭(%). 나머지는 값 글자 자리다. */
const LONGEST_STAGE = 62;

function rangeText(from = '', to = ''): string {
  return isDay(from) && isDay(to) ? fullRangeName(from, to) : '';
}

function rangeLine({ date_from: from, date_to: to, prev_date_from, prev_date_to }: DateRange): string {
  const current = rangeText(from, to);
  if (!current || !from || !to) return '';
  const previous = rangeText(prev_date_from, prev_date_to);
  return `조회 ${current} (${formatCount(daysBetween(from, to))}일)${previous ? ` · 비교 대상 ${previous}` : ''}`;
}

/** 지금 보는 기간과 자료를 받은 시각. */
export function renderRangeLine({ root, data }: Screen): void {
  setText(find(root, '[data-settlement-range]'), rangeLine(data.range ?? {}));
  setText(find(root, '[data-settlement-stamp]'), loadedAtText());
}

function drawAging({ root, tip }: Screen, rows: readonly LabeledAmount[]): void {
  const host = find(root, '#foms-settle-aging-chart');
  if (!host) return;
  drawColumnChart(host, tip, {
    height: 300, captions: true, twoLineLabels: true, tickCount: 3,
    name: '미수금 aging 5구간 — 경과일이 길수록 진한 주황',
    groups: rows.map((row, index) => ({
      label: row.label, subLabel: `${formatCount(row.count)}건`,
      bars: [{ color: agingColor(index), value: toMan(row.amount), caption: formatTick(toMan(row.amount)) }],
    })),
    tipTitle: (index) => `경과 ${rows[index]?.label ?? ''}`,
    tipRows: (index) => [
      { color: agingColor(index), value: formatWon(rows[index]?.amount), label: '미수 잔금' },
      { value: `${formatCount(rows[index]?.count)}건`, label: '주문 수' },
    ],
  });
}

/** 아직 받지 못한 잔금을 지난 날수로 나눠 보인다. 가장 오래된 구간에 돈이 남았으면 따로 알린다. */
export function renderAging(screen: Screen): void {
  const { root, data } = screen;
  const rows = data.aging ?? [];
  const empty = sumOf(rows, (row) => row.count) === 0;
  showEmpty(root, 'aging', empty);
  if (empty) find(root, '#foms-settle-aging-chart')?.replaceChildren();
  else drawAging(screen, rows);

  const oldest = rows[rows.length - 1];
  const critical = !empty && oldest && (oldest.count ?? 0) > 0;
  find(root, '[data-settlement-aging-critical]')?.classList.toggle('s-hidden', !critical);
  if (critical) {
    setText(find(root, '[data-settlement-aging-critical-text]'),
      `${oldest.label} 장기 미수 ${formatCount(oldest.count)}건 · ${formatWon(oldest.amount)} — 우선 회수 대상`);
  }
  const { count = 0, amount } = data.aging_unknown ?? {};
  showNote(root, '[data-settlement-aging-unknown]', count === 0 ? '' : (
    `완료일 미상 미수 ${formatCount(count)}건 · ${formatWon(amount)}`
    + ' — 경과일을 산출할 수 없어 위 버킷 밖에서 따로 셉니다.'));
  setText(find(root, '[data-settlement-aging-sub]'),
    `잔금 입금 미확인 ${formatCount(data.kpi?.receivable_count)}건 · 기간 무관 전체`);
}

function factLine(color: string, text: string, tail = ''): HTMLElement {
  const line = make('div', 's-fact', [withStyle(make('i', 's-fdot'), { '--s-dot': color }), make('span', '', text)]);
  if (tail) line.append(make('span', 's-tail', tail));
  return line;
}

function statusLines(status: SettlementStatus, completed: number, deduction: number): HTMLElement[] {
  const issued = status.issued_count ?? 0;
  const percent = shareOf(issued, completed);
  const deducted = (status.deductions_by_department ?? []).filter((row) => (row.amount ?? 0) > 0);
  return [
    make('div', 's-srow', [
      make('span', '', ['청구완료 ', make('b', '', `${formatCount(issued)}건`)]),
      meter(percent, '청구완료'),
      make('span', 's-pct', `${percent.toFixed(1)}%`),
    ]),
    make('div', 's-srow-sub', `청구 대기 ${formatCount(status.pending_count)}건`),
    factLine('#fab219', `현금영수증 발행 대기 ${formatCount(status.cash_receipt_requested)}건`,
      `발행 완료 ${formatCount(status.cash_receipt_issued)}건`),
    factLine(REVENUE_COLOR,
      `AS 유상 확정 ${formatCount(status.as_billing_paid_count)}건 · ${formatWon(status.as_billing_paid_amount)}`),
    factLine('#9aa3af', `부서 귀속 차감 계 ${formatWon(deduction)}`,
      deducted.map((row) => `${row.label} ${formatWonAsMan(row.amount)}`).join(' · ') || '차감 기록 없음'),
  ];
}

/** 이 기간에 끝난 주문의 청구 · 현금영수증 · AS 청구 · 부서 차감이 어디까지 됐는지. */
export function renderSettlementStatus({ root, data }: Screen): void {
  const body = find(root, '[data-settlement-status-body]');
  if (!body) return;
  const status = data.settlement_status ?? {};
  const completed = data.kpi?.completed_count ?? 0;
  const deduction = deductionTotal(data);
  const nothingDone = [
    status.issued_count, status.cash_receipt_requested, status.cash_receipt_issued, status.as_billing_paid_count, deduction,
  ].every((value) => !value);
  setText(find(root, '[data-settlement-status-sub]'), `기간 완료 ${formatCount(completed)}건 기준`);
  showEmpty(root, 'settlement_status', nothingDone);
  body.replaceChildren(...(completed === 0
    ? [make('div', 's-srow-sub', '이 기간에 완료된 주문이 없어 정산 처리 대상도 없습니다.')]
    : statusLines(status, completed, deduction)));
}

function stageRow(stage: StageAmount, ratio: number, tip: Screen['tip']): HTMLElement {
  const name = stage.label || stage.stage || '';
  const bar = withStyle(make('div', 's-stage-bar'), { '--s-bar-pct': `${(ratio * LONGEST_STAGE).toFixed(2)}%` });
  const row = make('div', 's-stage-row', [
    make('span', 's-stage-lbl', name),
    make('div', 's-stage-track', [bar, amountAndCount('s-stage-val', stage.amount, stage.count)]),
  ]);
  row.setAttribute('data-settlement-stage', stage.stage ?? '');
  onHover(row, tip, `${name} 단계`, [
    { color: REVENUE_COLOR, value: formatWon(stage.amount), label: '물린 금액' },
    { value: `${formatCount(stage.count)}건`, label: '진행 주문' },
    { value: formatWon(averageOf(stage.amount, stage.count)), label: '건당 평균' },
  ]);
  return row;
}

/** 단계마다 걸려 있는 금액. 출고가가 하나도 없으면 막대가 사라지므로 건수로 폭을 잡는다. */
export function renderStages({ root, data, tip }: Screen): void {
  const stages = data.stages ?? [];
  const amounts = stages.map((stage) => stage.amount ?? 0);
  const values = Math.max(0, ...amounts) > 0 ? amounts : stages.map((stage) => stage.count ?? 0);
  const largest = Math.max(0, ...values);
  showEmpty(root, 'stages', stages.length === 0);
  find(root, '#foms-settle-stages')?.replaceChildren(...stages.map((stage, index) => (
    stageRow(stage, largest > 0 ? (values[index] ?? 0) / largest : 0, tip))));
}
