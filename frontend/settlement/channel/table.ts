/** 네이버 정산 탭의 표. 좁은 화면에서는 줄이 카드로 접히므로 칸마다 열 이름을 달아 둔다. */

import { make } from '../lib/dom';
import { isNumber } from '../lib/money';
import { moneyCell, note } from './parts';
import { UNKNOWN } from './text';
import type { LedgerKind, Row } from './model';

export interface Column {
  key: string;
  title: string;
  /** 번호 · 코드 값(한글 이름이 따로 온다) · 글 · 금액 */
  kind: 'id' | 'code' | 'text' | 'money';
}

export const LEDGER_COLUMNS: Record<LedgerKind, readonly Column[]> = {
  case: [
    { key: 'order_id', title: '주문번호', kind: 'id' },
    { key: 'product_order_id', title: '상품주문번호', kind: 'id' },
    { key: 'product_order_type', title: '유형', kind: 'code' },
    { key: 'settle_type', title: '구분', kind: 'code' },
    { key: 'purchaser_name', title: '구매자명', kind: 'text' },
    { key: 'product_name', title: '상품명', kind: 'text' },
    { key: 'pay_settle_amount', title: '결제 정산', kind: 'money' },
    { key: 'total_pay_commission_amount', title: '수수료', kind: 'money' },
    { key: 'settle_expect_amount', title: '정산 예정', kind: 'money' },
  ],
  commission: [
    { key: 'order_no', title: '주문번호', kind: 'id' },
    { key: 'product_order_id', title: '상품주문번호', kind: 'id' },
    { key: 'product_name', title: '상품명', kind: 'text' },
    { key: 'commission_type', title: '수수료 유형', kind: 'code' },
    { key: 'pay_means_type', title: '결제수단', kind: 'code' },
    { key: 'commission_basis_amount', title: '기준 금액', kind: 'money' },
    { key: 'commission_amount', title: '수수료', kind: 'money' },
  ],
  vat_case: [
    { key: 'settle_basis_date', title: '정산 기준일', kind: 'text' },
    { key: 'order_id', title: '주문번호', kind: 'id' },
    { key: 'product_order_id', title: '상품주문번호', kind: 'id' },
    { key: 'detail_type', title: '구분', kind: 'code' },
    { key: 'status', title: '상태', kind: 'code' },
    { key: 'product_name', title: '상품명', kind: 'text' },
    { key: 'total_sales_amount', title: '총매출', kind: 'money' },
    { key: 'taxation_sales_amount', title: '과세', kind: 'money' },
    { key: 'tax_exemption_sales_amount', title: '면세', kind: 'money' },
  ],
};

export function valueCell(row: Row, { key, kind }: Column): HTMLTableCellElement {
  const value = row[key];
  if (kind === 'money') return moneyCell('td', isNumber(value) ? value : null);
  if (kind === 'code') return make('td', '', String(row[`${key}_label`] || value || UNKNOWN));
  const text = value === null || value === undefined || value === '' ? UNKNOWN : String(value);
  const cell = make('td', kind === 'id' ? 's-ch-id' : '', text);
  // 좁은 칸에서 잘린 글은 마우스를 올려 읽는다.
  if (kind === 'text' && value) cell.title = text;
  return cell;
}

/** 표 하나를 만든다. `extra` 는 자료에서 바로 읽지 않고 따로 만든 칸의 이름이다. */
export function dataTable(
  columns: readonly Column[], extra: readonly string[], rows: readonly HTMLElement[][], foot?: HTMLElement,
): HTMLElement {
  const titles = [...columns.map(({ title }) => title), ...extra];
  const head = titles.map((title, index) => make('th', columns[index]?.kind === 'money' ? 's-ch-num' : '', title));
  const body = rows.map((cells) => {
    cells.forEach((cell, index) => cell.setAttribute('data-label', titles[index] ?? ''));
    return make('tr', '', cells);
  });
  const table = make('table', 's-ch-table', [make('thead', '', [make('tr', '', head)]), make('tbody', '', body)]);
  if (foot) table.append(foot);
  return make('div', 's-ch-tablewrap', [table]);
}

/** 우리 주문과 이어졌는지. */
function matchCell(row: Row): HTMLElement {
  const status = String(row['match_status'] || 'NA').toUpperCase();
  if (status === 'UNMATCHED') return make('td', '', [make('span', 's-ch-badge s-ch-badge--warn', '미연결')]);
  if (status !== 'MATCHED') return make('td', '', [make('span', 's-ch-badge s-ch-badge--muted', '해당 없음')]);
  const cell = make('td', '', [make('span', 's-ch-badge s-ch-badge--ok', 'FOMS 연결')]);
  if (row['foms_order_id']) cell.append(make('span', 's-ch-dep-cnt', ` #${String(row['foms_order_id'])}`));
  return cell;
}

function rawText(value: unknown): string {
  if (value === null || value === undefined) return '';
  return typeof value === 'object' ? JSON.stringify(value) : String(value);
}

/** 네이버가 준 값을 빠짐없이 펼쳐 보는 칸. */
function rawCell({ raw }: Row): HTMLElement {
  const details = make('details', 's-ch-raw', [make('summary', '', '원본 필드 보기')]);
  if (raw && typeof raw === 'object') {
    const rows = Object.entries(raw)
      .sort(([left], [right]) => (left < right ? -1 : 1))
      .map(([key, value]) => make('tr', '', [make('th', '', key), make('td', '', rawText(value))]));
    details.append(make('table', 's-ch-raw-tbl', [make('tbody', '', rows)]));
  } else {
    details.append(note('이 행에는 원본 스냅샷이 없습니다.'));
  }
  return make('td', '', [details]);
}

/** 장부 한 종류의 표. 우리 주문과 이어졌는지는 건별 정산에만 있다. */
export function ledgerTable(kind: LedgerKind, rows: readonly Row[]): HTMLElement {
  const columns = LEDGER_COLUMNS[kind];
  const isCase = kind === 'case';
  return dataTable(columns, isCase ? ['FOMS 연결', '원본'] : ['원본'], rows.map((row) => [
    ...columns.map((column) => valueCell(row, column)), ...(isCase ? [matchCell(row)] : []), rawCell(row),
  ]));
}
