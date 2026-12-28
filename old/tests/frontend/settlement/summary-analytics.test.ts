/** 분석 탭. 담당자 · 단계 · 차감 · 수금 · 미수 · AS 숫자와 색 단계를 본다. */

import { describe, expect, it } from 'vitest';
import type { Aggregates } from '../../../frontend/settlement/summary/model';
import { isShown, press, textOf, textsOf } from '../support/screen';
import { cssValues, openSummary, rowsOf } from './summary-screen';

async function openAnalytics(data: Aggregates, prepare?: (shell: HTMLElement) => void): Promise<HTMLElement> {
  const { shell } = await openSummary({ data, prepare: (_, root) => prepare?.(root) });
  await press(shell, '[data-settlement-tab="analytics"]');
  return shell;
}

const MANAGERS = [40, 30, 20, 10].map((revenue, index) => ({ manager: `시험담당${index + 1}`, revenue: revenue * 100_000, count: index + 1 }));

describe('담당자별 매출', () => {
  it('가장 많은 사람을 기준으로 막대와 색을 나누고 합계를 적는다', async () => {
    const shell = await openAnalytics({ managers: MANAGERS, managers_total: { revenue: 12_000_000, count: 15 } });
    const bars = '#foms-settle-an-managers .s-bbar';
    expect(cssValues(shell, bars, '--s-bar-pct').map(parseFloat)).toEqual([92, 69, 46, 23]);
    expect(new Set(cssValues(shell, bars, '--s-bar-color'))).toEqual(new Set(['#104281', '#2a78d6', '#5598e7']));
    expect(textsOf(shell, '#foms-settle-an-managers .s-blab')).toEqual(MANAGERS.map((row) => row.manager));
    expect(textsOf(shell, '#foms-settle-an-manager-legend .s-lg')).toEqual(['100만 미만', '100만~200만', '200만~300만', '300만 이상']);
    expect(textOf(shell, '[data-settlement-an-manager-total]')).toMatch(/^합계 1,200만원 · 15건 — /);
    expect(textOf(shell, '[data-settlement-an-manager-sub]')).toBe('기간 · 출고가 · 4명');
  });

  it('서버가 담당자 자료를 안 준 계정에는 그 카드를 감춘다', async () => {
    const shell = await openAnalytics({});
    expect(isShown(shell, '[data-settlement-manager-card]')).toBe(false);
  });
});

it('채널 표는 건당 평균을 적고 네이버를 바로 아래 줄에 둔다', async () => {
  const shell = await openAnalytics({ brand_channels: [
    {
      channel: 'home', label: '시험홈', actual_revenue: 6_000_000, actual_count: 4, naver_actual_revenue: 1_000_000, naver_actual_count: 2,
      expected_revenue: 1, expected_count: 1, naver_expected_revenue: 1, naver_expected_count: 1,
    },
    { channel: 'shop', label: '시험몰', actual_revenue: 0, actual_count: 0, expected_revenue: 1, expected_count: 1 },
  ] });
  expect(rowsOf(shell, '#foms-settle-an-channel-table')).toEqual([
    ['채널', '매출', '건수', '건당 평균'], ['시험홈', '600만', '4', '150만'], ['└ 그중 네이버', '100만', '2', '50만'], ['시험몰', '0', '0', '—'],
  ]);
});

it.each([
  { name: '매출로 막대를 나눈다', revenue: 1_000_000, bars: ['50.00%', '50.00%'], note: '일반 · 라홈 · 실제 매출(시공완료) 출고가' },
  { name: '매출이 모두 0 원이면 건수로 나눈다', revenue: 0, bars: ['75.00%', '25.00%'], note: '기간 · 건수 기준(매출 0원)' },
])('채널 막대는 $name', async ({ revenue, bars, note }) => {
  const shell = await openAnalytics({ brand_channels: [
    { channel: 'home', label: '일반', actual_revenue: revenue, actual_count: 6, expected_count: 6 },
    { channel: 'shop', label: '라홈', actual_revenue: revenue, actual_count: 2, expected_count: 2 },
  ] });
  expect(cssValues(shell, '#foms-settle-an-channel-bar .s-chseg', '--s-seg-pct')).toEqual(bars);
  expect(textOf(shell, '[data-settlement-an-channel-sub]')).toBe(note);
});

it('수금액에는 예약금과 잔금만 넣고, 더 받은 돈과 미수는 따로 적는다', async () => {
  const shell = await openAnalytics({ kpi: {
    collected_deposit: 3_000_000, collected_balance: 7_000_000, overpaid_total: 200_000, receivable_total: 4_000_000, receivable_count: 5,
  } });
  expect(textsOf(shell, '#foms-settle-an-collect .s-dbox-label')).toEqual(['수금 근사 · 예약금', '수금 근사 · 잔금(입금 확인분)']);
  expect(textsOf(shell, '#foms-settle-an-collect .s-dbox-val')).toEqual(['300만원', '700만원']);
  expect(textOf(shell, '[data-settlement-an-overpaid]')).toMatch(/^과입금 20만원 은 /);
  expect(textOf(shell, '[data-settlement-an-receivable]')).toBe('미수(잔금 입금 미확인) 400만원 · 5건 — 기간 무관 전체');
});

it('더 받은 돈이 없으면 과입금 안내를 감춘다', async () => {
  const shell = await openAnalytics({ kpi: { overpaid_total: 0 } });
  expect(isShown(shell, '[data-settlement-an-overpaid]')).toBe(false);
});

it('부서 차감은 기록이 있는 부서만 적고 합계를 낸다', async () => {
  const shell = await openAnalytics({ settlement_status: { deductions_by_department: [
    { label: '시험생산', amount: 60_000, count: 2 }, { label: '시험영업', amount: 0, count: 0 }, { label: '시험시공', amount: 30_000, count: 1 },
  ] } });
  expect(textsOf(shell, '#foms-settle-an-deductions .s-blab')).toEqual(['시험생산', '시험시공']);
  expect(textOf(shell, '[data-settlement-an-deduction-total]')).toMatch(/^차감 합계 9만원 · /);
});

it('AS 유상 비중은 완료 전체가 아니라 AS 건수로 나눈다', async () => {
  const shell = await openAnalytics({
    kpi: { completed_count: 20 },
    settlement_status: {
      as_total_count: 5, as_billing_paid_count: 1, as_billing_free_count: 3, as_billing_undecided_count: 1, issued_count: 15, pending_count: 5,
    },
  });
  expect(textOf(shell, '[data-settlement-an-as-sub]')).toBe('기간 완료 20건 중 AS 5건');
  const [paid, issued] = textsOf(shell, '#foms-settle-an-as-meters .s-mrow');
  expect(paid).toMatch(/유상 비중 \(AS 5건 중 1건\).*20\.0%/);
  expect(issued).toMatch(/정산 청구완료 15건 \/ 대기 5건.*75\.0%/);
});
