/** 마감 기록 [세부]: 그 줄 아래에 마감 때 굳힌 줄을 표로 펼친다. 계산하지 않고 굳힌 숫자 그대로 보인다. */

import { make } from '../lib/dom';
import { ratePct, won } from './format';
import { orderLink, td } from './row';
import type { Closing, ClosingLine, Tab } from './state';
import { DEAL_LABELS } from './words';

const HEADS: readonly (readonly [string, string])[] = [
  ['시공 달', ''], ['고객명 · 품목', ''], ['거래구분', ''], ['출고가', 's-ops-num'], ['시공비', 's-ops-num'],
  ['차감', 's-ops-num'], ['요율', 's-ops-num'], ['수수료', 's-ops-num'], ['구분', ''],
];

function nameCell(line: ClosingLine): HTMLTableCellElement {
  const cell = td('s-cm-product');
  if (line.order_id) cell.append(orderLink(line.order_id, line.label));
  else cell.textContent = line.label || '-';
  return cell;
}

function lineRow(line: ClosingLine): HTMLTableRowElement {
  const adjusted = line.kind === 'ADJUST';
  const percent = ratePct(line.rate_bp);
  return make('tr', adjusted ? 's-cm-detail-adjust' : '', [
    td('', line.completion_month || ''),
    nameCell(line),
    td('', DEAL_LABELS[line.deal_type ?? ''] || line.deal_type || ''),
    td('s-ops-num', won(line.shipping_price)),
    td('s-ops-num', won(line.install_cost)),
    td('s-ops-num', line.deduction_total ? won(line.deduction_total) : ''),
    td('s-ops-num', percent ? `${percent}%` : ''),
    td('s-ops-num', won(line.commission)),
    td('', adjusted ? '조정' : ''),
  ]);
}

/** 합계 · 세금 · 실지급 한 줄. 세금은 그 세금 방식의 칸만 보인다. */
function summaryText(item: Closing): string {
  const parts = [`합계 ${won(item.gross)}원`];
  if (item.tax_type === 'WITHHOLD_3_3') {
    parts.push(`소득세 ${won(item.tax_income)}원`, `지방소득세 ${won(item.tax_local)}원`);
  } else if (item.tax_type === 'VAT_10') {
    parts.push(`부가세 ${won(item.vat)}원`);
  }
  parts.push(`실지급 ${won(item.net)}원`);
  if (item.closed_at) parts.push(`마감 ${String(item.closed_at).slice(0, 10)}`);
  return parts.join(' · ');
}

function headRow(): HTMLTableRowElement {
  return make('tr', '', HEADS.map(([text, className]) => {
    const cell = make('th', className, text);
    cell.scope = 'col';
    return cell;
  }));
}

function detailTable(item: Closing): HTMLDivElement {
  const lines = (Array.isArray(item.lines) ? item.lines : [])
    .filter((line): line is ClosingLine => !!line && typeof line === 'object');
  if (!lines.length) return make('div', 's-cm-detail', [make('p', 's-cm-state', '이 마감에는 줄이 없어요.')]);
  const table = make('table', 's-ops-grid s-cm-grid s-cm-detail-grid', [
    make('thead', '', [headRow()]),
    make('tbody', '', lines.map(lineRow)),
  ]);
  return make('div', 's-cm-detail', [table, make('p', 's-cm-detail-sum', summaryText(item))]);
}

export function detailButton(item: Closing): HTMLButtonElement {
  const button = make('button', 's-ops-btn s-ops-btn--xs', '세부');
  button.type = 'button';
  button.setAttribute('data-settlement-cm-closing-detail', String(item.id));
  button.setAttribute('aria-expanded', 'false');
  return button;
}

function detailRow(item: Closing, id: string, span: number): HTMLTableRowElement {
  const cell = make('td', '', [detailTable(item)]);
  cell.colSpan = span;
  const line = make('tr', 's-cm-detail-row', [cell]);
  line.setAttribute('data-settlement-cm-closing-detail-row', id);
  return line;
}

function mark(button: Element, open: boolean): void {
  button.textContent = open ? '접기' : '세부';
  button.setAttribute('aria-expanded', String(open));
}

/** 마감 기록 한 줄 아래의 세부 표를 펼치거나 접는다. */
export function toggleDetail(tab: Tab, button: Element): void {
  const row = button.closest('tr');
  if (!row) return;
  const next = row.nextElementSibling;
  if (next && next.hasAttribute('data-settlement-cm-closing-detail-row')) {
    next.remove();
    mark(button, false);
    return;
  }
  const id = button.getAttribute('data-settlement-cm-closing-detail');
  const item = tab.state.closings.find((each) => String(each.id) === String(id));
  if (!item) return;
  row.parentNode?.insertBefore(detailRow(item, String(id), row.children.length || 6), row.nextSibling);
  mark(button, true);
}
