/** 분석 탭의 담당자 · 단계 · 부서 차감 · 수금 · AS 카드. */

import { find, setHidden, setText } from '../lib/dom';
import { formatCount, formatWon, formatWonAsMan, sumOf } from '../lib/money';
import { renderAnalyticsChannels } from './channels';
import { renderAnalyticsKpis } from './kpi';
import { agingColor, deductionTotal, OWED_COLOR, shareOf, showEmpty } from './model';
import type { Screen } from './model';
import { ANALYTICS_TREND, renderTrend, renderUnknownCompletion } from './trend';
import { averageOf, drawBars, drawRampLegend, makeRamp, meterRow, showNote, statBox } from './widgets';

/** 담당자별 매출. 볼 권한이 없으면 응답에 이 칸이 없다. 빈 카드는 실적이 0 으로 읽히므로 카드째 감춘다. */
function renderManagers({ root, data, tip }: Screen): void {
  const { managers, managers_total: total = {} } = data;
  setHidden(find(root, '[data-settlement-manager-card]'), !managers);
  if (!managers) return;
  const empty = managers.length === 0;
  const ramp = makeRamp(managers.map((manager) => manager.revenue));
  showEmpty(root, 'managers', empty);
  drawRampLegend(find(root, '#foms-settle-an-manager-legend'), ramp.edges);
  drawBars(find(root, '#foms-settle-an-managers'), tip, managers.map(({ manager, revenue = 0, count = 0 }) => ({
    label: manager, amount: revenue, count, color: ramp.colorOf(revenue), tipTitle: manager,
    tipRows: [
      { color: ramp.colorOf(revenue), value: formatWon(revenue), label: '매출' },
      { value: `${formatCount(count)}건`, label: '완료 주문' },
      { value: formatWon(averageOf(revenue, count)), label: '건당 평균' },
    ],
  })));
  showNote(root, '[data-settlement-an-manager-total]', empty ? '' : (
    `합계 ${formatWon(total.revenue)} · ${formatCount(total.count)}건`
    + ' — 기간 매출 전체와 같습니다(미지정 담당자 포함).'));
  if (!empty) {
    setText(find(root, '[data-settlement-an-manager-sub]'), `기간 · 출고가 · ${formatCount(managers.length)}명`);
  }
}

function renderStages({ root, data, tip }: Screen): void {
  const stages = data.stages ?? [];
  const ramp = makeRamp(stages.map((stage) => stage.amount));
  showEmpty(root, 'an_stages', stages.length === 0);
  drawRampLegend(find(root, '#foms-settle-an-stage-legend'), ramp.edges);
  drawBars(find(root, '#foms-settle-an-stages'), tip, stages.map(({ label, stage, amount = 0, count = 0 }) => {
    const name = label || stage || '';
    return {
      label: name, amount, count, color: ramp.colorOf(amount), tipTitle: `${name} 단계`,
      tipRows: [
        { color: ramp.colorOf(amount), value: formatWon(amount), label: '물린 금액' },
        { value: `${formatCount(count)}건`, label: '진행 주문' },
        { value: formatWon(averageOf(amount, count)), label: '건당 평균' },
      ],
    };
  }));
}

function renderDeductions({ root, data, tip }: Screen): void {
  const rows = (data.settlement_status?.deductions_by_department ?? []).filter((row) => (row.amount ?? 0) > 0);
  showEmpty(root, 'an_deductions', rows.length === 0);
  drawBars(find(root, '#foms-settle-an-deductions'), tip, rows.map(({ label, department, amount = 0, count = 0 }) => {
    const name = label || department || '';
    return {
      label: name, amount, count, color: OWED_COLOR, tipTitle: `${name} 귀속 차감`,
      tipRows: [
        { color: OWED_COLOR, value: formatWon(amount), label: '차감액' },
        { value: `${formatCount(count)}건`, label: '기록된 건' },
      ],
    };
  }));
  showNote(root, '[data-settlement-an-deduction-total]', rows.length === 0 ? '' : (
    `차감 합계 ${formatWon(deductionTotal(data))} · 기록이 없는 부서는 줄을 내지 않습니다.`));
}

/** 받은 돈과 아직 못 받은 돈. 잔금보다 더 받은 금액은 합계에 들지 않아 따로 적는다. */
function renderCollection({ root, data, tip }: Screen): void {
  const { kpi = {}, aging = [] } = data;
  const overpaid = kpi.overpaid_total ?? 0;
  const empty = sumOf(aging, (row) => row.count) === 0;
  find(root, '#foms-settle-an-collect')?.replaceChildren(
    statBox('수금 근사 · 예약금', formatWonAsMan(kpi.collected_deposit), '원', '완료월 귀속', 's-dbox s-dbox--col'),
    statBox('수금 근사 · 잔금(입금 확인분)', formatWonAsMan(kpi.collected_balance), '원', '완료월 귀속', 's-dbox s-dbox--col'),
  );
  showNote(root, '[data-settlement-an-overpaid]', overpaid > 0
    ? `과입금 ${formatWon(overpaid)} 은 위 수금액에 포함되지 않습니다(잔금 0 클램프 밖).` : '');
  setText(find(root, '[data-settlement-an-receivable]'),
    `미수(잔금 입금 미확인) ${formatWon(kpi.receivable_total)} · ${formatCount(kpi.receivable_count)}건 — 기간 무관 전체`);
  showEmpty(root, 'an_aging', empty);
  drawBars(find(root, '#foms-settle-an-aging'), tip, (empty ? [] : aging).map(({ label, amount = 0, count = 0 }, index) => ({
    label, amount, count, color: agingColor(index), tipTitle: `경과 ${label}`,
    tipRows: [
      { color: agingColor(index), value: formatWon(amount), label: '미수 잔금' },
      { value: `${formatCount(count)}건`, label: '주문 수' },
    ],
  })));
}

/** 끝난 주문 가운데 AS 의 청구 구분과, 청구가 어디까지 됐는지. */
function renderAfterService({ root, data }: Screen): void {
  const status = data.settlement_status ?? {};
  const { as_total_count: total = 0, as_billing_paid_count: paid = 0, issued_count: issued = 0 } = status;
  const completed = data.kpi?.completed_count ?? 0;
  showEmpty(root, 'an_as', total === 0);
  setText(find(root, '[data-settlement-an-as-sub]'), `기간 완료 ${formatCount(completed)}건 중 AS ${formatCount(total)}건`);
  find(root, '#foms-settle-an-as')?.replaceChildren(...(total === 0 ? [] : [
    statBox('AS 유상', formatCount(paid), '건', formatWon(status.as_billing_paid_amount)),
    statBox('AS 무상', formatCount(status.as_billing_free_count), '건', '청구 없음'),
    statBox('AS 미확정', formatCount(status.as_billing_undecided_count), '건', '청구 판정 전'),
  ]));
  find(root, '#foms-settle-an-as-meters')?.replaceChildren(
    ...(total === 0 ? [] : [meterRow(`유상 비중 (AS ${formatCount(total)}건 중 ${formatCount(paid)}건)`, shareOf(paid, total))]),
    meterRow(`정산 청구완료 ${formatCount(issued)}건 / 대기 ${formatCount(status.pending_count)}건`, shareOf(issued, completed)),
  );
}

export function renderAnalytics(screen: Screen): void {
  if (!find(screen.root, '[data-settlement-analytics-grid]')) return;
  renderAnalyticsKpis(screen);
  renderTrend(screen, ANALYTICS_TREND);
  renderUnknownCompletion(screen, ANALYTICS_TREND);
  renderAnalyticsChannels(screen);
  renderManagers(screen);
  renderStages(screen);
  renderDeductions(screen);
  renderCollection(screen);
  renderAfterService(screen);
}
