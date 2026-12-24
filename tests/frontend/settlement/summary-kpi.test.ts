/** 맨 위 숫자 카드. 큰 금액 · 증감 · 달성률이 틀리면 직원이 매출을 잘못 안다. */

import { describe, expect, it } from 'vitest';
import type { Aggregates } from '../../../frontend/settlement/summary/model';
import { textOf } from '../support/screen';
import { cssValues, day, openSummary } from './summary-screen';

function cardOf(shell: HTMLElement, key: string): string[] {
  return ['.s-kpi-value', '.s-kpi-delta', '.s-kpi-sub'].map((part) => textOf(shell, `[data-settlement-kpi="${key}"] ${part}`));
}

describe('요약 탭', () => {
  it('예상 · 실제 · 달성률을 앞 기간과 견줘 보인다', async () => {
    const { shell } = await openSummary({ data: { forecast: {
      expected_revenue: 220_000_000, actual_revenue: 110_005_000, expected_count: 1010, actual_count: 4,
      prev: { expected_revenue: 200_000_000, actual_revenue: 137_506_250 },
    } } });
    expect(cardOf(shell, 'expected')).toEqual(['2억 2,000만원', '▲ +10.0%vs 11월', '1,010건 · 단계 무관, 시공일 기준']);
    expect(cardOf(shell, 'actual')).toEqual(['1억 1,001만원', '▼ −20.0%vs 11월', '4건 · 시공완료(완료 · AS접수 · AS완료)']);
    expect(cardOf(shell, 'rate')).toEqual(['50.0%', '남은 예상 1억 1,000만원 · 1,006건', '실제 ÷ 예상 · 11월 68.8%']);
    expect(cssValues(shell, '[data-settlement-kpi="rate"] .s-meter-fill', '--s-meter-pct')).toEqual(['50.0%']);
  });

  it('견줄 앞 기간이 없으면 증감 대신 까닭을 적는다', async () => {
    const { shell } = await openSummary({ data: { forecast: { expected_revenue: 0, expected_count: 1, expected_unpriced_count: 1 } } });
    expect(cardOf(shell, 'expected')).toEqual(['0원', '비교 기간에 시공일 잡힌 주문 없음', '1건 · 단계 무관, 시공일 기준 · 출고가 미산출 1건']);
    expect(cardOf(shell, 'actual')[1]).toBe('비교 기간에 시공완료 없음');
    expect(cardOf(shell, 'rate')).toEqual(['—', '남은 예상 0원 · 1건', '실제 ÷ 예상']);
  });

  it('실제가 예상보다 많으면 남은 예상은 0 이고, 달성률은 100% 를 넘겨 적는다', async () => {
    const { shell } = await openSummary({ data: { forecast: {
      expected_revenue: 1_000_000, actual_revenue: 1_500_000, expected_count: 1, actual_count: 2,
    } } });
    expect(cardOf(shell, 'rate').slice(0, 2)).toEqual(['150.0%', '남은 예상 0원 · 0건']);
    expect(cssValues(shell, '[data-settlement-kpi="rate"] .s-meter-fill', '--s-meter-pct')).toEqual(['100.0%']);
  });

  it.each([
    { name: '구간이 하나면', buckets: [day(1, 100)], marks: 0 },
    { name: '모두 0 이면', buckets: [day(1, 0), day(2, 0)], marks: 0 },
    { name: '값이 이어지면', buckets: [day(1, 100), day(2, 50)], marks: 2 },
  ])('$name 작은 추세선 그림의 수는 $marks 이다', async ({ buckets, marks }) => {
    const { shell } = await openSummary({ data: { forecast: { buckets } } });
    expect(shell.querySelectorAll('#foms-settle-kpis .s-kpi-spark svg')).toHaveLength(marks);
  });
});

const deductionOf = (amount: number) => ({ deductions_by_department: [{ label: '시험부서', amount, count: 1 }] });

describe('분석 탭', () => {
  it('넉 장이 저마다 제 값과 앞 기간 값을 보인다', async () => {
    const { shell } = await openSummary({ data: {
      kpi: { revenue: 30_000_000, completed_count: 12, avg_shipping_price: 2_500_000 },
      prev_totals: { revenue: 30_010_000, completed_count: 10, avg_shipping_price: 3_001_000, deduction_total: 400_000 },
      settlement_status: deductionOf(300_000),
    } });
    expect(cardOf(shell, 'an-revenue')).toEqual(['3,000만원', '= −0.0%vs 11월', '시공일 기준 · 12건']);
    expect(cardOf(shell, 'an-completed')).toEqual(['12건', '▲ +20.0%vs 11월', '이전 구간 10건']);
    expect(cardOf(shell, 'an-avg')).toEqual(['250만원', '▼ −16.7%vs 11월', '이전 구간 300만원']);
    expect(cardOf(shell, 'an-deduction')).toEqual(['30만원', '▼ −25.0%vs 11월', '기간 완료 건에 기록된 귀속 차감']);
  });

  it.each<{ name: string; data: Aggregates; key: string; tone: string }>([
    { name: '매출이 늘면', data: { kpi: { revenue: 2 }, prev_totals: { revenue: 1 } }, key: 'an-revenue', tone: 's-good' },
    { name: '매출이 줄면', data: { kpi: { revenue: 1 }, prev_totals: { revenue: 2 } }, key: 'an-revenue', tone: 's-bad' },
    { name: '차감이 늘면', data: { settlement_status: deductionOf(2), prev_totals: { deduction_total: 1 } }, key: 'an-deduction', tone: 's-bad' },
    { name: '차감이 줄면', data: { settlement_status: deductionOf(1), prev_totals: { deduction_total: 2 } }, key: 'an-deduction', tone: 's-good' },
  ])('$name 증감을 $tone 색으로 칠한다', async ({ data, key, tone }) => {
    const { shell } = await openSummary({ data });
    expect(shell.querySelector(`[data-settlement-kpi="${key}"] .s-kpi-delta`)?.className).toBe(`s-kpi-delta ${tone}`);
  });
});
