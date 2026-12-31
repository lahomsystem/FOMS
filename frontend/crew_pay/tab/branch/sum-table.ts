/** 지사 내역 표 아래의 세전 · 세후 합계표. 금액은 서버가 준 값이다. */

import { add, make } from '../dom';
import type { Person } from '../types';
import type { Amount } from '../words';
import { won } from '../words';
import type { Branch } from './types';

type Column = 'construction' | 'extras' | 'freight' | 'adjustment';
type Values = Partial<Record<Column, Amount>>;

const COLUMNS: readonly (readonly [Column, string])[] = [['construction', '시공비'], ['extras', '추가'], ['freight', '운임']];

function sumRow(className: string, name: string, columns: readonly (readonly [Column, string])[], values: Values | null | undefined, total: Amount) {
  return add(make('tr', className), make('th', '', name),
    ...columns.map(([key]) => make('td', '', values ? won(values[key]) : '')), make('td', '', won(total)));
}

/** 지난달 조정이 있는 달에만 그 칸을 둔다. */
export function sumTable(person: Person, branch: Branch): HTMLElement {
  const columns = Number(person.adjustment) ? [...COLUMNS, ['adjustment', '지난달 조정'] as const] : COLUMNS;
  const table = add(make('table'),
    add(make('thead'), add(make('tr'), make('th'), ...columns.map(([, name]) => make('th', '', name)), make('th', '', '합계'))),
    add(make('tbody'),
      sumRow('', '세전', columns, person, person.total),
      sumRow('is-after', '세후', columns, branch.after_tax, person.pay)));
  const parts = `실측 ${won(branch.measure_total)} + 시공 · AS ${won(branch.install_total)} + 운영비용 ${won(branch.monthly_total)}`;
  return add(make('div', 's-ipb-total'), add(make('div', 's-ipb-totalbox'), table),
    make('p', 's-ipp-phelp', `시공비 ${won(person.construction)}원 = ${parts}`));
}
