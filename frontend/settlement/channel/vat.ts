/** 부가세. 아직 나오지 않은 달은 0원 표 대신 안내를 보인다. */

import { make } from '../lib/dom';
import { formatCount } from '../lib/money';
import { ledgerFoot } from './ledger-foot';
import type { Dashboard, Row, Vat } from './model';
import { cardHead, emptyBox, moneyCell } from './parts';
import type { Query } from './query';
import { dataTable, ledgerTable, valueCell } from './table';
import type { Column } from './table';

const AMOUNTS: readonly Column[] = [
  { key: 'total_sales', title: '총매출', kind: 'money' },
  { key: 'taxation_sales', title: '과세매출', kind: 'money' },
  { key: 'tax_exemption_sales', title: '면세매출', kind: 'money' },
  { key: 'credit_card', title: '신용카드', kind: 'money' },
  { key: 'cash_income_deduction', title: '현금(소득공제)', kind: 'money' },
  { key: 'cash_outgoing_evidence', title: '현금(지출증빙)', kind: 'money' },
  { key: 'cash_exclusion_issuance', title: '현금(발급제외)', kind: 'money' },
  { key: 'other', title: '기타', kind: 'money' },
];
const COLUMNS: readonly Column[] = [{ key: 'date', title: '정산 기준일', kind: 'text' }, ...AMOUNTS];

function banner(availableTo: string | null | undefined): HTMLElement {
  const box = make('div', 's-ch-banner', [
    make('b', '', `부가세 자료는 ${availableTo || '전월 말일'}까지 제공됩니다.`),
    make('span', '', ' 당월분은 익월 마감 후에 조회됩니다.'),
  ]);
  box.setAttribute('data-foms-no-autodismiss', '');
  return box;
}

function footnotes(): HTMLElement {
  return make('div', 's-ch-note', [
    make('div', '', '부가세 과세표준은 통장 입금액(정산액)이 아니라 결제금액 총액입니다.'),
    make('div', '', '네이버가 차감한 수수료는 네이버 발행 세금계산서로 매입세액 공제받으세요.'),
  ]);
}

function dayTable(rows: readonly Row[], { total = {}, final }: Vat): HTMLElement {
  const title = `합계 (${formatCount(rows.length)}일)${final ? ' · 확정' : ''}`;
  const foot = make('tr', '', [make('th', '', title), ...AMOUNTS.map(({ key }) => moneyCell('td', total[key]))]);
  const lines = rows.map((row) => COLUMNS.map((column) => valueCell(row, column)));
  return dataTable(COLUMNS, [], lines, make('tfoot', 's-ch-total', [foot]));
}

function details({ ledger }: Dashboard, query: Query): HTMLElement[] {
  if (ledger.kind !== 'vat_case' || !ledger.rows.length) return [];
  return [
    cardHead('부가세 건별 원장', '조회 구간의 건별 자료'), ledgerTable('vat_case', ledger.rows),
    ...ledgerFoot(query, ledger.pagination),
  ];
}

export function vatLedger(data: Dashboard, query: Query): HTMLElement[] {
  const { rows = [], available_to: availableTo } = data.vat;
  if (!rows.length) {
    return [banner(availableTo), emptyBox(data.sync, '이 기간의 부가세 자료가 아직 제공되지 않았습니다.'), footnotes()];
  }
  return [banner(availableTo), dayTable(rows, data.vat), footnotes(), ...details(data, query)];
}
