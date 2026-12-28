/** 보류·한도 카드를 누르면 열리는 날짜별 표. 합계는 모두 서버가 더한 값이다. */

import { make } from '../lib/dom';
import { formatCount } from '../lib/money';
import type { Dashboard, HoldAmounts, Holdback } from './model';
import { cardHead, emptyBox, moneyCell, note, hideWithClass } from './parts';
import { dataTable, valueCell } from './table';
import type { Column } from './table';
import { signedWonText, UNKNOWN, wonText } from './text';

export const HOLDBACK_PANEL_ID = 'foms-settle-ch-holdback-detail';

const COLUMNS: readonly Column[] = [
  { key: 'date', title: '정산 예정일', kind: 'text' },
  { key: 'settle_method_label', title: '입금 방식', kind: 'text' },
  { key: 'pay_holdback', title: '지급 보류', kind: 'money' },
  { key: 'settlement_limit', title: '정산 한도', kind: 'money' },
  { key: 'amount', title: '합계', kind: 'money' },
];

function footRow(title: string, count: string, sums: HoldAmounts): HTMLElement {
  return make('tr', '', [
    make('th', '', title), make('th', '', count), moneyCell('th', sums.pay_holdback),
    moneyCell('th', sums.settlement_limit), moneyCell('th', sums.amount), make('th'),
  ]);
}

function dayTable({ rows, count, total, window: { held, released } }: Holdback): HTMLElement {
  const lines = rows.map((row) => [
    ...COLUMNS.map((column) => valueCell(row, column)), make('td', '', row['completed'] ? '완료' : '미완료'),
  ]);
  return dataTable(COLUMNS, ['정산 완료'], lines, make('tfoot', '', [
    footRow('합계', `${formatCount(count)}행`, total),
    footRow('보류(음수) 합', UNKNOWN, held),
    footRow('해제(양수) 합', UNKNOWN, released),
  ]));
}

/** 잡힌 날과 풀린 날이 다른 기간에 들 수 있어, 기간과 상관없는 잔액을 함께 적는다. */
function balanceNote(balance: NonNullable<Holdback['balance']>): HTMLElement {
  return note(`적재 구간 전체 누적 잔액 ${wonText(balance.net.amount)}(보류 ${wonText(balance.held.amount)}`
    + ` · 해제 ${signedWonText(balance.released.amount)}, ${balance.since || UNKNOWN}~${balance.until || UNKNOWN})`);
}

export function holdbackPanel({ holdback, sync }: Dashboard, open: boolean): HTMLElement {
  const panel = make('div', 's-ch-card s-ch-kpi-detail', [cardHead(
    '지급 보류·한도 일자별 상세',
    '일별 정산 행 기준 · 부호는 네이버 원본 그대로 — 같은 금액이 음수 뒤 양수로 다시 오면 보류와 해제의 짝입니다',
  )]);
  panel.id = HOLDBACK_PANEL_ID;
  hideWithClass(panel, !open);
  if (holdback.balance) panel.append(balanceNote(holdback.balance));
  panel.append(holdback.rows.length ? dayTable(holdback) : emptyBox(sync, '이 기간에 지급 보류·한도 보류 행이 없습니다.'));
  return panel;
}
