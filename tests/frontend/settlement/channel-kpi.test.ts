/** 네이버 탭 맨 위 숫자 카드 여섯과, 보류 카드를 누르면 열리는 날짜별 표. */

import { describe, expect, it } from 'vitest';
import type { DailyBucket, Dashboard, Kpi } from '../../../frontend/settlement/channel/model';
import { need, textOf, textsOf } from '../support/screen';
import { keyDown, openChannel, seen, SYNCED, tap } from './channel-screen';
import { rowsOf } from './summary-screen';

const tile = (key: string, part: string): string => `[data-settlement-ch-kpi="${key}"] .s-ch-kpi-${part}`;
const HOLDBACK = '[data-settlement-ch-kpi="holdback"]';
const PANEL = '#foms-settle-ch-holdback-detail';
const day = (date: string, changes: Partial<DailyBucket> = {}): DailyBucket => ({ date, completed: false, ...changes });

async function openKpi(kpi: Kpi, changes: Partial<Dashboard> = {}): Promise<HTMLElement> {
  return (await openChannel({ data: { kpi, ...changes } })).shell;
}

const KPI: Kpi = {
  settled_amount: 1_250_000, expected_amount: -389_000, commission_total: -61_234, commission_rate: 0.04567,
  holdback_amount: -200_000, match_rate: 0.9876, case_count: 1234, expected_account_amount: 300_000,
  expected_charge_amount: -689_000, unmatched_count: 7, unmatched_amount: 910_000, unmatched_pending_count: 4,
  unmatched_unlinked_count: 3, unmatched_aging: { d90_plus: { count: 1, amount: 50_000 } },
};

describe('숫자 카드', () => {
  it('카드 여섯에 이름과 금액을 적고, 음수는 빼기표와 빨간 글자로 알린다', async () => {
    const shell = await openKpi(KPI);
    expect(textsOf(shell, '.s-ch-kpi-label'))
      .toEqual(['정산 완료액', '미입금 정산액', '수수료 합계', '실효 수수료율', '보류·한도', '주문 매칭률']);
    expect(textsOf(shell, '.s-ch-kpi-value')).toEqual(['₩1,250,000', '-₩389,000', '-₩61,234', '4.57%', '-₩200,000', '98.8%']);
    expect(textsOf(shell, '.s-ch-kpi-value.s-ch-neg')).toEqual(['-₩389,000', '-₩61,234', '-₩200,000']);
  });

  it('카드 아래에 금액이 어떻게 나뉘는지 적고, 모르는 값은 0 이 아니라 줄표로 적는다', async () => {
    const none = { pay_holdback: 0, settlement_limit: 0, amount: 0 };
    const shell = await openKpi(KPI, {
      daily: [day('2026-12-01', { pay_settle: 1_000_000 }), day('2026-12-02', { pay_settle: 340_000 })],
      holdback: {
        rows: [], count: 12, total: none,
        window: { held: { amount: -260_000 }, released: { amount: 60_000 }, net: { amount: -200_000 } },
      },
    });
    expect(['expected', 'commission_rate', 'holdback', 'match'].map((key) => textOf(shell, tile(key, 'sub')))).toEqual([
      '일별 정산 금액 중 미완료분 · 건별 「정산 예정 금액」과 다름 · 계좌 ₩300,000 · 충전금 상계 -₩689,000 · 입금 방식 미정 —',
      '분자 -₩61,234 / 분모 ₩1,340,000(결제 정산액)',
      '지급 보류 + 정산 한도 초과분 · 창 안 보류 -₩260,000 · 해제 +₩60,000 · 일자별 12행 — 눌러서 펼치기',
      'FOMS 미연결 7건 · ₩910,000(90일+ ₩50,000) · 워크벤치 대기 4 · 수집 전 3 · 정산 건수 1,234건',
    ]);
  });

  it('비율을 셈할 수 없으면 줄표와 그 까닭을 적는다', async () => {
    const shell = await openKpi({ commission_rate: null, match_rate: null });
    expect(['commission_rate', 'match'].map((key) => [textOf(shell, tile(key, 'value')), textOf(shell, tile(key, 'delta'))]))
      .toEqual([['—', '분모(결제 정산액)가 0 입니다'], ['—', '이 기간에 상품주문 행이 없습니다']]);
  });

  it('작은 추세선은 날이 이틀 이상일 때만 그린다', async () => {
    const one = await openKpi(KPI, { daily: [day('2026-12-01')] });
    expect(one.querySelectorAll('.s-ch-kpi-spark')).toHaveLength(0);
  });

  it('작은 추세선은 끝난 날의 돈과 남은 날의 돈을 따로 그린다', async () => {
    const shell = await openKpi(KPI, { daily: [
      day('2026-12-01', { completed: true, settle_amount: 100 }), day('2026-12-02', { settle_amount: 100 }),
      day('2026-12-03', { settle_amount: 100 }),
    ] });
    const heights = (key: string): number[] => {
      const line = need(shell, `${tile(key, 'spark')} polyline, ${tile(key, 'spark')} path`);
      const numbers = (line.getAttribute('points') ?? line.getAttribute('d') ?? '').match(/-?[\d.]+/g) ?? [];
      return numbers.map(Number).filter((_, index) => index % 2 === 1).slice(0, 3);
    };
    const [settled, expected] = [heights('settled'), heights('expected')];
    expect([settled[0]! < settled[1]!, settled[1] === settled[2]]).toEqual([true, true]);
    expect([expected[0]! > expected[1]!, expected[1] === expected[2]]).toEqual([true, true]);
  });
});

describe('앞 기간과 견주기', () => {
  it.each<[string, Kpi, string, string]>([
    ['늘면', { settled_amount: 1250, prev: { settled_amount: 1000 } }, '▲ +25.0% 전기(10-02~11-15) 대비', 's-ch-up'],
    ['줄면', { settled_amount: 900, prev: { settled_amount: 1000 } }, '▼ -10.0% 전기(10-02~11-15) 대비', 's-ch-down'],
    ['거의 같으면', { settled_amount: 10_004, prev: { settled_amount: 10_000 } }, '= +0.0% 전기(10-02~11-15) 대비', 's-ch-flat'],
    ['0.1% 만 달라도', { settled_amount: 10_006, prev: { settled_amount: 10_000 } }, '▲ +0.1% 전기(10-02~11-15) 대비', 's-ch-up'],
    ['앞 기간이 0원이면', { settled_amount: 900, prev: { settled_amount: 0 } }, '전기 비교 기준 없음', 's-ch-flat'],
    ['앞 기간이 음수면', { settled_amount: 900, prev: { settled_amount: -100 } }, '전기 비교 기준 없음', 's-ch-flat'],
    ['앞 기간을 모르면', { settled_amount: 900 }, '전기 비교 기준 없음', 's-ch-flat'],
  ])('%s 그에 맞는 글과 색으로 적는다', async (_, kpi, text, color) => {
    const shell = await openKpi(kpi);
    expect(textOf(shell, tile('settled', 'delta'))).toBe(text);
    expect(need(shell, tile('settled', 'delta')).classList.contains(color)).toBe(true);
  });

  it('수수료는 음수로 오지만 더 많이 떼였으면 늘었다고 적는다', async () => {
    const shell = await openKpi({ commission_total: -1200, prev: { commission_total: -1000 } });
    expect(textOf(shell, tile('commission', 'delta'))).toBe('▲ +20.0% 전기(10-02~11-15) 대비');
  });
});

const HELD: Dashboard['holdback'] = {
  rows: [
    { date: '2026-12-01', settle_method_label: '계좌 입금', pay_holdback: -300_000, settlement_limit: 0, amount: -300_000, completed: true },
    { date: '2026-12-03', settle_method_label: '', pay_holdback: 100_000, settlement_limit: null, amount: 100_000, completed: false },
  ],
  count: 2, total: { pay_holdback: -200_000, settlement_limit: 0, amount: -200_000 },
  window: {
    held: { pay_holdback: -300_000, settlement_limit: -1, amount: -300_001 },
    released: { pay_holdback: 100_000, settlement_limit: 2, amount: 100_002 }, net: { amount: -200_000 },
  },
  balance: { held: { amount: -900_000 }, released: { amount: 400_000 }, net: { amount: -500_000 }, since: '2026-10-01', until: '2026-12-30' },
};

describe('보류 카드', () => {
  it('누르거나 Enter · 빈칸을 치면 날짜별 표를 여닫고, 다른 글쇠에는 가만히 있는다', async () => {
    const shell = await openKpi(KPI, { holdback: HELD });
    const states = (): unknown[] => [seen(shell, PANEL), need(shell, HOLDBACK).getAttribute('aria-expanded')];
    expect(states()).toEqual([false, 'false']);
    await tap(shell, HOLDBACK);
    expect(states()).toEqual([true, 'true']);
    for (const [key, open] of [['Enter', false], [' ', true], ['Tab', true], ['a', true]] as const) {
      keyDown(need(shell, HOLDBACK), key);
      expect([key, ...states()]).toEqual([key, open, String(open)]);
    }
  });

  it('펼쳐 둔 표는 장부를 다시 받아도 펼쳐 둔다', async () => {
    const shell = await openKpi(KPI, { holdback: HELD });
    await tap(shell, HOLDBACK);
    await tap(shell, '[data-settlement-ch-ledger="commission"]');
    expect([seen(shell, PANEL), need(shell, HOLDBACK).getAttribute('aria-expanded')]).toEqual([true, 'true']);
  });

  it('날짜마다의 금액과 보류 합 · 해제 합 · 지금까지 쌓인 잔액을 적는다', async () => {
    const shell = await openKpi(KPI, { holdback: HELD });
    expect(rowsOf(shell, `${PANEL} table`)).toEqual([
      ['정산 예정일', '입금 방식', '지급 보류', '정산 한도', '합계', '정산 완료'],
      ['2026-12-01', '계좌 입금', '-₩300,000', '₩0', '-₩300,000', '완료'],
      ['2026-12-03', '—', '₩100,000', '—', '₩100,000', '미완료'],
      ['합계', '2행', '-₩200,000', '₩0', '-₩200,000', ''],
      ['보류(음수) 합', '—', '-₩300,000', '-₩1', '-₩300,001', ''],
      ['해제(양수) 합', '—', '₩100,000', '₩2', '₩100,002', ''],
    ]);
    expect(textOf(shell, `${PANEL} .s-ch-note`))
      .toBe('적재 구간 전체 누적 잔액 -₩500,000(보류 -₩900,000 · 해제 +₩400,000, 2026-10-01~2026-12-30)');
  });

  it.each([
    ['보류된 날이 없으면', SYNCED, ['이 기간에 지급 보류·한도 보류 행이 없습니다.', '적재 구간은 2026-10-01 ~ 2026-12-30 입니다.']],
    ['적재 구간을 모르면', { status: 'OK' }, ['이 기간에 지급 보류·한도 보류 행이 없습니다.']],
    ['한 번도 동기화하지 않았으면', { never: true },
      ['아직 동기화되지 않았습니다', '[지금 동기화]를 누르면 네이버에서 정산 자료를 받아옵니다. 0 이라는 뜻이 아닙니다.']],
  ])('%s 표 대신 그 까닭을 적는다', async (_, sync, texts) => {
    const shell = await openKpi({}, { sync });
    expect(textsOf(shell, `${PANEL} .s-ch-empty > *`)).toEqual(texts);
  });
});
