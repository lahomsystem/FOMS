/** 요약 탭의 채널 · 미수 · 정산 현황 · 단계 카드. */

import { describe, expect, it } from 'vitest';
import { isShown, press, textOf, textsOf } from '../support/screen';
import { AGGREGATES, aggregatesReply, cssValues, openSummary, tipOf } from './summary-screen';

const CHANNELS = [
  {
    channel: 'home', label: '시험홈', actual_revenue: 60_000_000, expected_revenue: 80_000_000, actual_count: 6, expected_count: 8,
    naver_actual_revenue: 15_000_000, naver_expected_revenue: 0, naver_actual_count: 2, naver_expected_count: 3,
  },
  { channel: 'shop', label: '시험몰', actual_revenue: 20_000_000, expected_revenue: 20_000_000, actual_count: 2, expected_count: 2 },
];

describe('채널별 매출', () => {
  it('막대는 채널끼리 견준 비율이고, 네이버는 그 채널 안에 끼워 보인다', async () => {
    const { shell } = await openSummary({ data: { brand_channels: CHANNELS } });
    expect(textsOf(shell, '[data-settlement-channel-total]')).toEqual(['8,000만원', '1억원']);
    expect(cssValues(shell, '#foms-settle-channel-bar .s-chseg', '--s-seg-pct')).toEqual(['75.00%', '25.00%']);
    expect(cssValues(shell, '#foms-settle-channel-bar .s-chseg-inner', '--s-inner-pct')).toEqual(['25.00%']);
    expect(textsOf(shell, '#foms-settle-channel-bar .s-chseg-inner')).toEqual(['네이버 (19%)']);
    expect(textsOf(shell, '#foms-settle-channel-legend .s-chrow')).toEqual([
      expect.stringMatching(/^시험홈실제 6,000만원 \(75\.0%\) · 예상 8,000만원 \(80\.0%\) · 6 \/ 8건$/),
      expect.stringMatching(/^그중 네이버실제 1,500만원 \(시험홈의 25\.0%\) · 예상 0원 · 2 \/ 3건$/),
      expect.stringMatching(/^시험몰실제 2,000만원 \(25\.0%\) · 예상 2,000만원 \(20\.0%\) · 2 \/ 2건$/),
    ]);
  });
});

describe('미수', () => {
  const AGING = '#foms-settle-aging-chart';

  it('구간마다 금액을 막대로 보이고, 가장 오래된 구간을 따로 알린다', async () => {
    const { shell } = await openSummary({ data: {
      kpi: { receivable_count: 1200, receivable_total: 9_000_000 },
      aging: [
        { label: '0~30일', amount: 5_000_000, count: 4 }, { label: '31~60일', amount: 0, count: 0 }, { label: '90일+', amount: 1_000_000, count: 2 },
      ],
      aging_unknown: { count: 3, amount: 700_000 },
    } });
    expect(textOf(shell, '[data-settlement-aging-sub]')).toBe('잔금 입금 미확인 1,200건 · 기간 무관 전체');
    expect(textsOf(shell, `${AGING} .s-cap-t`)).toEqual(['500만', '0', '100만']);
    expect(textOf(shell, '[data-settlement-aging-critical-text]')).toBe('90일+ 장기 미수 2건 · 100만원 — 우선 회수 대상');
    expect(textOf(shell, '[data-settlement-aging-unknown]')).toMatch(/^완료일 미상 미수 3건 · 70만원 — /);
    expect(isShown(shell, '[data-settlement-aging-unknown]')).toBe(true);
  });

  it('오래된 구간일수록 진한 색으로 그리고, 마우스를 올리면 그 구간의 금액과 건수를 보인다', async () => {
    const aging = [1, 2, 3, 4, 5].map((step) => ({ label: `구간 ${step}`, amount: step * 1_000_000, count: step }));
    const { shell } = await openSummary({ data: { aging } });
    const colors = Array.from(shell.querySelectorAll(`${AGING} .s-cgrp path`), (bar) => bar.getAttribute('fill'));
    expect(colors).toEqual(['#f19979', '#eb6834', '#c74b12', '#9f3701', '#752600']);
    expect(tipOf(shell, shell.querySelectorAll(`${AGING} .s-ghit`)[1]!)).toEqual(['경과 구간 2', '200만원 미수 잔금', '2건 주문 수']);
  });

  it('미수가 없는 답을 다시 받으면 앞서 그린 막대를 지운다', async () => {
    const { shell, server } = await openSummary({ data: { aging: [{ label: '0~30일', amount: 5_000_000, count: 4 }] } });
    expect(textsOf(shell, `${AGING} .s-cap-t`)).toEqual(['500만']);
    server.on(AGGREGATES, () => aggregatesReply({ aging: [{ label: '0~30일', amount: 0, count: 0 }] }));
    await press(shell, '[data-settlement-granularity="week"]');
    expect([textOf(shell, AGING), isShown(shell, '[data-settlement-empty="aging"]')]).toEqual(['', true]);
  });

  it('오래된 미수도 완료일 모르는 미수도 없으면 알림을 감춘다', async () => {
    const { shell } = await openSummary({ data: { aging: [{ label: '0~30일', amount: 1, count: 1 }, { label: '90일+', amount: 0, count: 0 }] } });
    expect(['critical', 'unknown'].map((part) => isShown(shell, `[data-settlement-aging-${part}]`))).toEqual([false, false]);
  });
});

describe('정산 현황', () => {
  it('청구 비율은 완료 건수로 나누고, 차감이 0 원인 부서는 적지 않는다', async () => {
    const { shell } = await openSummary({ data: {
      kpi: { completed_count: 8 },
      settlement_status: {
        issued_count: 2, pending_count: 4, cash_receipt_requested: 3, cash_receipt_issued: 1, as_billing_paid_count: 1, as_billing_paid_amount: 120_000,
        deductions_by_department: [
          { label: '시험생산', amount: 50_000, count: 2 }, { label: '시험영업', amount: 0, count: 1 }, { label: '시험시공', amount: 30_000, count: 1 },
        ],
      },
    } });
    const text = textOf(shell, '[data-settlement-status-body]');
    for (const part of ['청구완료 2건', '25.0%', '청구 대기 4건', '발행 대기 3건', '발행 완료 1건', '유상 확정 1건 · 12만원', '차감 계 8만원', '시험생산', '시험시공']) {
      expect(text).toContain(part);
    }
    expect(text).not.toContain('시험영업');
  });

  it('차감이 하나도 없으면 없다고 적는다', async () => {
    const { shell } = await openSummary({ data: { kpi: { completed_count: 1 } } });
    expect(textOf(shell, '[data-settlement-status-body]')).toContain('차감 기록 없음');
  });

  it('완료된 주문이 없으면 숫자 대신 까닭을 적는다', async () => {
    const { shell } = await openSummary({ data: { kpi: { completed_count: 0 } } });
    expect(textOf(shell, '[data-settlement-status-body]')).toContain('이 기간에 완료된 주문이 없어');
    expect(isShown(shell, '[data-settlement-empty="settlement_status"]')).toBe(true);
  });
});

describe('단계별 물린 금액', () => {
  const stages = (amounts: [number, number]) => [
    { stage: 'A', label: '시험접수', amount: amounts[0], count: 2 }, { stage: 'B', label: '시험생산', amount: amounts[1], count: 1 },
  ];

  it.each([
    { name: '금액으로 막대를 그린다', amounts: [1_000_000, 4_000_000] as [number, number], bars: ['15.5%', '62.0%'] },
    { name: '금액이 모두 0 이면 건수로 그린다', amounts: [0, 0] as [number, number], bars: ['62.0%', '31.0%'] },
  ])('$name', async ({ amounts, bars }) => {
    const { shell } = await openSummary({ data: { stages: stages(amounts) } });
    const widths = cssValues(shell, '#foms-settle-stages .s-stage-bar', '--s-bar-pct').map((value) => `${parseFloat(value).toFixed(1)}%`);
    expect(widths).toEqual(bars);
  });

  it('마우스를 올리면 건당 평균까지 보인다', async () => {
    const { shell } = await openSummary({ data: { stages: stages([1_000_000, 4_000_000]) } });
    const row = shell.querySelector('#foms-settle-stages .s-stage-row')!;
    expect(tipOf(shell, row)).toEqual(['시험접수 단계', '100만원 물린 금액', '2건 진행 주문', '50만원 건당 평균']);
  });
});
