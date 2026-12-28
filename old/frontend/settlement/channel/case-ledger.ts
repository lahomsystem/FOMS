/** 건별 정산. 줄을 날짜마다 묶어 접고, 이 쪽에 줄이 있는 첫 날짜만 펼쳐 둔다. */

import { make } from '../lib/dom';
import { formatCount } from '../lib/money';
import { ledgerFoot } from './ledger-foot';
import type { Dashboard, Ledger, Row } from './model';
import { emptyBox, note } from './parts';
import type { Query } from './query';
import { ledgerTable } from './table';
import { wonText } from './text';

const DATE_FIELDS: Readonly<Record<string, string>> = {
  complete: 'settle_complete_date', basis: 'settle_basis_date', pay: 'pay_date',
};

/** 줄이 속한 날짜. 정산 예정일이 비었으면 네이버에서 조회한 날로 본다. */
function dateOf(row: Row, { kind, axis }: Ledger): string {
  const field = kind === 'vat_case' ? 'settle_basis_date' : DATE_FIELDS[axis.basis];
  return String((field ? row[field] : row['settle_expect_date'] || row['search_date']) || '');
}

function rowsByDate(ledger: Ledger): Map<string, Row[]> {
  const days = new Map<string, Row[]>();
  for (const row of ledger.rows) {
    const day = dateOf(row, ledger);
    days.set(day, [...(days.get(day) ?? []), row]);
  }
  return days;
}

/** 묶음 머리의 합계는 기간 전체의 값이고, 펼친 표에는 이 쪽에 있는 줄만 나온다. */
function dayGroup(ledger: Ledger, group: Ledger['groups'][number], rows: readonly Row[]): HTMLDetailsElement {
  const total = `총 ${formatCount(group.count)}건 · ${wonText(group.amount)} · 이 페이지 ${formatCount(rows.length)}건`;
  return make('details', 's-ch-group', [
    make('summary', 's-ch-group-sum', [
      make('b', '', group.date || '날짜 미상'), make('span', 's-ch-group-meta', total),
    ]),
    rows.length ? ledgerTable(ledger.kind, rows) : note('이 날짜의 행은 다른 페이지에 있습니다.'),
  ]);
}

export function caseLedger({ ledger, sync }: Dashboard, query: Query): HTMLElement[] {
  if (!ledger.groups.length) return [emptyBox(sync, '이 조건에 맞는 정산 건이 없습니다 (0건).')];
  const days = rowsByDate(ledger);
  const pageRows = ledger.groups.map(({ date }) => days.get(date ?? '') ?? []);
  const firstFilled = pageRows.findIndex((rows) => rows.length);
  const groups = ledger.groups.map((group, index) => dayGroup(ledger, group, pageRows[index] ?? []));
  const first = groups[firstFilled];
  if (first) first.open = true;
  return [...groups, ...ledgerFoot(query, ledger.pagination)];
}
