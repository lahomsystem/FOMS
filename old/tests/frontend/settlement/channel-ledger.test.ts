/** 네이버 탭의 장부: 건별 정산과, 표가 어느 날짜를 기준으로 하는지. */

import { describe, expect, it } from 'vitest';
import type { Ledger, Row } from '../../../frontend/settlement/channel/model';
import { need, textOf, textsOf } from '../support/screen';
import { choose, ledgerFor, openChannel, tap } from './channel-screen';
import { rowsOf } from './summary-screen';

const BOX = '#foms-settle-ch-ledger';
const GROUPS = `${BOX} details.s-ch-group`;
const AXIS = `${BOX} .s-ch-ledger-axis`;
const AXIS_TAIL = ' · 위 KPI·차트는 늘 정산 예정일 기준';

async function openLedger(changes: Partial<Ledger>): Promise<HTMLElement> {
  return (await openChannel({ data: (sent) => ({ ledger: ledgerFor(sent, changes) }) })).shell;
}

const group = (date: string | null, count: number, amount = 0) => ({ date, count, amount });

describe('건별 정산', () => {
  it('줄을 날짜마다 묶고, 이 쪽에 줄이 있는 첫 날만 펼친다', async () => {
    const shell = await openLedger({
      groups: [group('2026-12-01', 5, 500), group('2026-12-02', 1200, -1000), group('2026-12-03', 1, 7), group(null, 1, 9)],
      rows: [
        { settle_expect_date: '2026-12-02', search_date: '2026-12-09', order_id: 'A1' }, { settle_expect_date: null, search_date: '2026-12-02', order_id: 'A2' },
        { settle_expect_date: '2026-12-03', order_id: 'A3' },
      ],
    });
    const groups = Array.from(shell.querySelectorAll<HTMLDetailsElement>(GROUPS));
    expect(groups.map((node) => [node.open, textOf(node, 'b'), textOf(node, '.s-ch-group-meta')])).toEqual([
      [false, '2026-12-01', '총 5건 · ₩500 · 이 페이지 0건'], [true, '2026-12-02', '총 1,200건 · -₩1,000 · 이 페이지 2건'],
      [false, '2026-12-03', '총 1건 · ₩7 · 이 페이지 1건'], [false, '날짜 미상', '총 1건 · ₩9 · 이 페이지 0건'],
    ]);
    expect(textOf(groups[0]!, '.s-ch-note')).toBe('이 날짜의 행은 다른 페이지에 있습니다.');
    expect(groups.map((node) => textsOf(node, 'td[data-label="주문번호"]'))).toEqual([[], ['A1', 'A2'], ['A3'], []]);
  });

  it.each([
    ['complete', '2026-12-05'], ['basis', '2026-12-06'], ['pay', '2026-12-07'], ['expect', '2026-12-04'],
  ])('기준을 %s 로 바꾸면 그 기준의 날짜(%s)로 묶는다', async (basis, date) => {
    const row = {
      settle_expect_date: '2026-12-04', settle_complete_date: '2026-12-05', settle_basis_date: '2026-12-06', pay_date: '2026-12-07',
    };
    const { shell } = await openChannel({ data: (sent) => ({ ledger: ledgerFor(sent, {
      rows: [row], groups: ['04', '05', '06', '07'].map((day) => group(`2026-12-${day}`, 1)),
    }) }) });
    await choose(shell, '[data-settlement-ch-basis]', basis);
    expect(textsOf(shell, `${GROUPS}[open] b`)).toEqual([date]);
  });

  it('정산 건이 없으면 없다고 적는다', async () => {
    expect(textOf(await openLedger({}), `${BOX} .s-ch-empty b`)).toBe('이 조건에 맞는 정산 건이 없습니다 (0건).');
  });

  it('칸마다 이름표를 달고, 한글 이름이 있으면 코드 대신 그것을 적는다', async () => {
    const shell = await openLedger({ rows: [{
      order_id: '20261201', product_order_id: 0, product_order_type: 'PROD_ORDER', product_order_type_label: '상품주문',
      settle_type: 'NORMAL', purchaser_name: '시험손님가', product_name: '시험 책상', pay_settle_amount: 100_000,
      total_pay_commission_amount: -3000, settle_expect_amount: '97000', match_status: 'MATCHED', foms_order_id: 12,
    }] });
    const cells = Array.from(shell.querySelectorAll(`${GROUPS} table.s-ch-table > tbody > tr > td`)).slice(0, 10);
    expect(cells.map((cell) => [cell.getAttribute('data-label'), cell.textContent])).toEqual([
      ['주문번호', '20261201'], ['상품주문번호', '0'], ['유형', '상품주문'], ['구분', 'NORMAL'], ['구매자명', '시험손님가'],
      ['상품명', '시험 책상'], ['결제 정산', '₩100,000'], ['수수료', '-₩3,000'], ['정산 예정', '—'], ['FOMS 연결', 'FOMS 연결 #12'],
    ]);
    expect([cells[0]!.className, cells[4]!.getAttribute('title'), cells[7]!.className]).toEqual(['s-ch-id', '시험손님가', 's-ch-num s-ch-neg']);
  });

  it.each<[Row, string, string]>([
    [{ match_status: 'unmatched' }, '미연결', 's-ch-badge--warn'], [{ match_status: 'MATCHED' }, 'FOMS 연결', 's-ch-badge--ok'],
    [{}, '해당 없음', 's-ch-badge--muted'],
  ])('우리 주문과 이어졌는지(%o)를 %s 으로 알린다', async (row, text, color) => {
    const badge = need(await openLedger({ rows: [row] }), 'td[data-label="FOMS 연결"] .s-ch-badge');
    expect([badge.parentElement!.textContent, badge.classList.contains(color)]).toEqual([text, true]);
  });

  it('네이버가 준 값을 이름순으로 모두 펼쳐 보인다', async () => {
    const shell = await openLedger({ rows: [{ raw: { zeta: 0, alpha: { inner: [1] }, middle: null } }, {}] });
    expect(rowsOf(shell, 'table.s-ch-raw-tbl')).toEqual([['alpha', '{"inner":[1]}'], ['middle', ''], ['zeta', '0']]);
    expect(textsOf(shell, 'details.s-ch-raw .s-ch-note')).toEqual(['이 행에는 원본 스냅샷이 없습니다.']);
  });
});

describe('표의 기준 날짜와 합계', () => {
  const axis = { basis: 'expect', label: '정산 예정일', supported: true, excluded: 0, shifted_out: 0 };

  it.each<[string, Partial<Ledger['axis']>, string]>([
    ['덧붙일 말이 없으면', {}, '표 날짜 축: 정산 예정일'],
    ['완료일이 없는 건이 있으면', { basis: 'complete', label: '정산 완료일', excluded: 1200 },
      '표 날짜 축: 정산 완료일 · 완료일이 없는 1,200건은 이 표에서 뺐습니다(정산 예정일 축에서 보세요)'],
    ['결제일이 없고 기간 밖인 건이 있으면', { basis: 'pay', label: '결제일', excluded: 2, shifted_out: 3 },
      '표 날짜 축: 결제일 · 결제일이 없는 2건은 이 표에서 뺐습니다(정산 예정일 축에서 보세요)'
      + ' · 이 축 날짜가 조회 기간 밖인 3건은 이 기간 표에 없습니다(정산 예정일 축에서 보세요)'],
  ])('%s 그만큼만 적는다', async (_, changes, text) => {
    expect(textOf(await openLedger({ axis: { ...axis, ...changes } }), AXIS)).toBe(text + AXIS_TAIL);
  });

  it('고른 날짜가 이 장부에 없으면 무엇으로 바꿔 보이는지 적는다', async () => {
    const { shell } = await openChannel({ data: (sent) => ({ basis: 'pay', ledger: ledgerFor(sent, { axis: { ...axis, supported: false } }) }) });
    expect(textOf(shell, AXIS)).toBe(`표 날짜 축: 정산 예정일 · 이 표에는 「결제일」 축이 없어 정산 예정일으로 보여 줍니다${AXIS_TAIL}`);
  });

  it('기간 합계를 적고, 건별 정산에만 KPI 와 다른 까닭을 붙인다', async () => {
    const shell = await openLedger({ totals: { count: 1234, amount: -500_000, amount_label: '정산 예정 금액' } });
    const sum = '이 축·이 기간 합계 1,234건 · Σ정산 예정 금액 -₩500,000';
    expect(textOf(shell, `${BOX} .s-ch-ledger-totals`))
      .toBe(`${sum} · 원장 금액 = 정산 예정 금액(수수료 차감 후·보류 전), KPI 정산 완료액 = 보류 반영 후 실입금`);
    await tap(shell, '[data-settlement-ch-ledger="commission"]');
    expect(textOf(shell, `${BOX} .s-ch-ledger-totals`)).toBe(sum);
  });
});
