/** 네이버 탭의 다른 장부 셋: 수수료 · 부가세 · 예외. */

import { describe, expect, it } from 'vitest';
import type { Commission, Dashboard, SettlementException, Vat } from '../../../frontend/settlement/channel/model';
import { need, textOf, textsOf } from '../support/screen';
import { ledgerFor, openChannel, seen, SYNCED, tap } from './channel-screen';
import { cssValues, rowsOf } from './summary-screen';

const BOX = '#foms-settle-ch-ledger';

async function openKind(name: string, data: Partial<Dashboard>, rows: Record<string, unknown>[] = []): Promise<HTMLElement> {
  const { shell } = await openChannel({ data: (sent) => ({ ledger: ledgerFor(sent, { rows }), ...data }) });
  await tap(shell, `[data-settlement-ch-ledger="${name}"]`);
  return shell;
}

describe('수수료', () => {
  const openFees = (commission: Commission, paid: number, rows?: Record<string, unknown>[]) => (
    openKind('commission', { commission, daily: [{ date: '2026-12-01', completed: true, pay_settle: paid }] }, rows)
  );

  it('종류마다의 몫을 가장 큰 것에 견준 막대와 금액으로 보인다', async () => {
    const shell = await openFees({ total: -50_000, by_type: [
      { type: 'SALE', label: '판매 수수료', amount: -40_000, share: 0.8 }, { type: 'PAY', amount: -10_000, share: 0.2 },
      { type: 'BACK', label: '환급', amount: 0, share: -0.1 },
    ] }, 1_100_000);
    expect(textOf(shell, `${BOX} .s-ch-card-sub`)).toBe('기간 -₩50,000 · 결제 정산액 대비 4.55%');
    expect(textsOf(shell, '.s-ch-rank')).toEqual(['판매 수수료-₩40,000 · 80.0%', 'PAY-₩10,000 · 20.0%', '환급₩0 · -10.0%']);
    expect(cssValues(shell, '.s-ch-rank-bar', '--s-ch-bar-pct')).toEqual(['92.00%', '23.00%', '0.00%']);
    expect(cssValues(shell, '.s-ch-share-seg', '--s-ch-seg-pct')).toEqual(['80.00%', '20.00%', '0.00%']);
    expect(need(shell, '.s-ch-share').getAttribute('aria-label')).toBe('판매 수수료 80.0%, PAY 20.0%, 환급 -10.0%');
  });

  it.each<[string, Commission['max_interlock'], string, string[]]>([
    ['한도를 모르면', { amount: 100 }, '상한 미설정', []], ['한도가 0원이면', { amount: 100, cap: 0 }, '상한 미설정', []],
    ['한도 안이면', { amount: 250, cap: 1000 }, '₩250 / ₩1,000 (25.0%)', ['25.0%']],
    ['한도를 넘으면', { amount: 3000, cap: 1000 }, '₩3,000 / ₩1,000 (100.0%)', ['100.0%']],
    ['음수면', { amount: -300, cap: 1000 }, '-₩300 / ₩1,000 (0.0%)', ['0.0%']],
  ])('매출 연동 수수료가 %s 그에 맞게 적는다', async (_, limit, text, widths) => {
    const shell = await openFees({ max_interlock: limit! }, 100);
    expect(textOf(shell, '.s-ch-meter-head b')).toBe(text);
    expect(cssValues(shell, '.s-ch-meter-fill', '--s-ch-meter-pct')).toEqual(widths);
  });

  it('건마다의 수수료를 표로 적는다', async () => {
    const shell = await openFees({}, 100, [{
      order_no: 'N1', product_order_id: 'P1', product_name: '시험 책상', commission_type: 'SALE', commission_type_label: '판매',
      pay_means_type: 'CARD', commission_basis_amount: 100_000, commission_amount: -3000,
    }]);
    expect(rowsOf(shell, `${BOX} table.s-ch-table`)).toEqual([
      ['주문번호', '상품주문번호', '상품명', '수수료 유형', '결제수단', '기준 금액', '수수료', '원본'],
      ['N1', 'P1', '시험 책상', '판매', 'CARD', '₩100,000', '-₩3,000', '원본 필드 보기이 행에는 원본 스냅샷이 없습니다.'],
    ]);
  });

  it('수수료도 건별 줄도 없으면 각각 없다고 적고, 비율은 줄표로 적는다', async () => {
    const shell = await openFees({ total: 0 }, 0);
    expect(textsOf(shell, `${BOX} .s-ch-empty b`))
      .toEqual(['이 기간에 수수료 행이 없습니다 (0건).', '이 조건에 맞는 수수료 상세가 없습니다 (0건).']);
    expect(textOf(shell, `${BOX} .s-ch-card-sub`)).toBe('기간 ₩0 · 결제 정산액 대비 —');
  });
});

describe('부가세', () => {
  const VAT: Vat = {
    available_to: '2026-11-30', final: true,
    rows: [{ date: '2026-11-01', total_sales: 1000, taxation_sales: 900, tax_exemption_sales: 100, credit_card: 700, other: -5 }],
    total: { total_sales: 1000, taxation_sales: 900, tax_exemption_sales: 100, credit_card: 700, other: -5 },
  };

  it('날마다의 매출과 기간 합계를 적고, 건별 줄이 있으면 아래에 붙인다', async () => {
    const shell = await openKind('vat', { vat: VAT }, [{
      settle_basis_date: '2026-11-01', order_id: 'V1', product_order_id: 'P1', detail_type: 'SALE', status: 'DONE', status_label: '확정',
      product_name: '시험 책상', total_sales_amount: 1000, taxation_sales_amount: 900, tax_exemption_sales_amount: 100,
    }]);
    const [days, cases] = Array.from(shell.querySelectorAll(`${BOX} .s-ch-tablewrap`));
    const amounts = ['₩1,000', '₩900', '₩100', '₩700', '—', '—', '—', '-₩5'];
    expect(rowsOf(days!, 'table')).toEqual([
      ['정산 기준일', '총매출', '과세매출', '면세매출', '신용카드', '현금(소득공제)', '현금(지출증빙)', '현금(발급제외)', '기타'],
      ['2026-11-01', ...amounts], ['합계 (1일) · 확정', ...amounts],
    ]);
    expect(rowsOf(cases!, 'table')[1]!.slice(0, 9))
      .toEqual(['2026-11-01', 'V1', 'P1', 'SALE', '확정', '시험 책상', '₩1,000', '₩900', '₩100']);
    expect(textOf(shell, `${BOX} .s-ch-banner b`)).toBe('부가세 자료는 2026-11-30까지 제공됩니다.');
  });

  it('아직 확정되지 않았으면 확정이라 하지 않고, 건별 줄이 없으면 그 표를 뺀다', async () => {
    const shell = await openKind('vat', { vat: { ...VAT, final: false } });
    expect([textOf(shell, 'tfoot th'), shell.querySelectorAll(`${BOX} table`).length]).toEqual(['합계 (1일)', 1]);
  });

  it('아직 나오지 않은 달은 0원 표 대신 안내를 보인다', async () => {
    const shell = await openKind('vat', { vat: {} });
    expect([textOf(shell, '.s-ch-banner b'), textOf(shell, `${BOX} .s-ch-empty b`), shell.querySelector(`${BOX} table`)])
      .toEqual(['부가세 자료는 전월 말일까지 제공됩니다.', '이 기간의 부가세 자료가 아직 제공되지 않았습니다.', null]);
  });
});

describe('예외', () => {
  const problem = (changes: Partial<SettlementException>): SettlementException => ({ amount: 0, ...changes });
  const openIssues = (exceptions: SettlementException[], data: Partial<Dashboard> = {}) => (
    openKind('exceptions', { exceptions, ...data })
  );

  it('까닭마다의 색과 금액 · 묵은 날수를 적고, 모르는 값은 줄표로 적는다', async () => {
    const shell = await openIssues([
      problem({ kind: 'SYNC_FAILED', label: '동기화 실패', amount: null }),
      problem({ kind: 'unmatched', label: '미연결', date: '2026-12-01', amount: -7000, age_days: 0 }),
      problem({ kind: 'COUNT_MISMATCH' }), problem({ kind: 'AMOUNT_DIFF' }), problem({ kind: 'UNLINKED' }),
      problem({ kind: 'NEGATIVE' }), problem({ kind: 'RETRO' }), problem({ kind: 'HOLD' }), problem({}),
    ]);
    expect(rowsOf(shell, `${BOX} table`).slice(0, 3)).toEqual([
      ['사유', '일자', '금액', '경과', '조치'], ['동기화 실패', '—', '—', '—', '—'], ['미연결', '2026-12-01', '-₩7,000', '0일', '—'],
    ]);
    expect(Array.from(shell.querySelectorAll(`${BOX} tbody .s-ch-badge`), (badge) => badge.className.split('--')[1]))
      .toEqual(['danger', 'warn', 'warn', 'warn', 'info', 'muted', 'muted', 'hold', 'hold']);
    expect(textsOf(shell, `${BOX} tbody .s-ch-badge`).slice(-2)).toEqual(['HOLD', '사유 미상']);
  });

  it('[열기]는 우리 사이트 안의 주소에만 붙인다', async () => {
    const urls = ['/naver/workbench?id=1', '//bad.example/x', 'https://bad.example/', 'javascript:alert(1)', '/'];
    const shell = await openIssues(urls.map((url) => problem({ action_url: url })));
    expect(Array.from(shell.querySelectorAll(`${BOX} td[data-label="조치"]`), (cell) => (
      cell.querySelector('a')?.getAttribute('href') ?? cell.textContent
    ))).toEqual(['/naver/workbench?id=1', '—', '—', '—', '—']);
  });

  it('단추에 모두 몇 건인지 적고, 표에는 몇 건만 보이는지와 미연결이 얼마나 묵었는지 적는다', async () => {
    const shell = await openIssues([problem({}), problem({})], {
      exception_totals: { total: 1234 }, exception_cap: 50,
      kpi: {
        unmatched_count: 7, unmatched_amount: 910_000, unmatched_settled_amount: 400_000, unmatched_pending_count: 4,
        unmatched_unlinked_count: 3, unmatched_aging: { lt30: { count: 5, amount: 500 }, d90_plus: { count: 2, amount: 50_000 } },
      },
    });
    expect(textOf(shell, '[data-settlement-ch-ledger="exceptions"]')).toBe('예외 1,234');
    expect(textsOf(shell, `${BOX} .s-ch-ledger-body > .s-ch-note`).slice(0, 3)).toEqual([
      '예외 1,234건 중 2건 표시(갈래별 상한 50)',
      'FOMS 미연결 7건 · ₩910,000(정산 완료 ₩400,000 · 90일+ ₩50,000) = 워크벤치 대기 4건(링크 있음·주문 미생성 — [열기]가 그 집으로 갑니다)'
      + ' + 수집 전 주문 3건(링크 없음 — [열기]가 수집 운영 화면으로 갑니다).',
      '정산 예정일 경과 · 30일 미만 5건 ₩500 · 30~59일 — · 60~89일 — · 90일+ 2건 ₩50,000 · 미래 —',
    ]);
  });

  it('미연결이 없으면 미연결 글을 뺀다', async () => {
    const shell = await openIssues([problem({})], { kpi: { unmatched_count: 0 } });
    expect(textsOf(shell, `${BOX} .s-ch-ledger-body > .s-ch-note`))
      .toEqual(['예외는 조회 구간 전체를 대상으로 계산됩니다. 소급 변경은 값을 덮어쓰지 않고 여기에 남깁니다.']);
  });

  it.each<[string, Dashboard['sync'], string[]]>([
    ['예외가 없으면', SYNCED, ['조치가 필요한 예외가 없습니다 (0건).', '마지막 동기화 12-16 05:30 기준입니다.']],
    ['한 번도 동기화하지 않았으면', { never: true },
      ['아직 동기화되지 않았습니다', '[지금 동기화]를 누르면 네이버에서 정산 자료를 받아옵니다. 0 이라는 뜻이 아닙니다.']],
  ])('%s 그렇다고 적고, 표의 기준 날짜와 거르는 칸은 감춘다', async (_, sync, texts) => {
    const shell = await openIssues([], { sync });
    expect(textsOf(shell, `${BOX} .s-ch-empty > *`)).toEqual(texts);
    expect(['switch-tools', 'type', 'q'].map((name) => seen(shell, `[data-settlement-ch-${name}]`))).toEqual([false, false, false]);
    expect(shell.querySelector(`${BOX} .s-ch-ledger-axis`)).toBeNull();
  });
});
