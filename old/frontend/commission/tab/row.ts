/** 표의 줄 하나를 그린다. 칸 차례는 회계팀 엑셀과 같고, 서버에서 온 글은 글자로만 넣는다. */

import { make } from '../lib/dom';
import { parseRateBp, parseWon, ratePct, shortDay, won } from './format';
import type { EditField, Row, Tab } from './state';
import { DEAL_LABELS, SELF_EDIT_LABELS, STATE_LABELS } from './words';

const ORDER_URL = '/erp/orders/';

export const td = (className: string, text = ''): HTMLTableCellElement => make('td', className, text);

export function orderLink(orderId: number | string, name: string | undefined): HTMLAnchorElement {
  const link = make('a', 's-cm-cust', String(name || '-'));
  link.href = ORDER_URL + encodeURIComponent(orderId);
  return link;
}

/** 입력 칸에 보일 값. 시공비는 쉼표, 요율은 % 다. */
export function inputText(row: Row, field: EditField): string {
  if (field === 'rate_override_bp') return ratePct(row.rate_override_bp);
  return row.install_cost === null || row.install_cost === undefined ? '' : won(row.install_cost);
}

/** 칸 글자가 줄의 저장값과 같은 값인지. 쉼표 · % 표기 차이는 무시한다. */
export function sameAsSaved(row: Row, field: EditField, text: string): boolean {
  const saved = field === 'rate_override_bp' ? row.rate_override_bp : row.install_cost;
  const typed = field === 'rate_override_bp' ? parseRateBp(text) : parseWon(text);
  return saved === null || saved === undefined ? typed === null : typed === Number(saved);
}

function numberInput(row: Row, field: EditField, label: string): HTMLInputElement {
  const rate = field === 'rate_override_bp';
  const input = make('input', rate ? 's-cm-input s-cm-input--rate' : 's-cm-input');
  input.type = 'text';
  input.inputMode = rate ? 'decimal' : 'numeric';
  input.autocomplete = 'off';
  input.setAttribute('data-settlement-cm-input', field);
  input.setAttribute('aria-label', label);
  const value = inputText(row, field);
  input.defaultValue = value; // 다시 그릴 때 "아직 저장 안 된 글자" 를 가리는 기준
  input.value = value;
  return input;
}

function commissionCell(row: Row): HTMLTableCellElement {
  const cell = td('s-ops-num');
  const empty = row.commission === null || row.commission === undefined;
  if (row.state === 'DONE') {
    cell.textContent = won(row.commission);
  } else if (row.state === 'FORECAST') {
    cell.className += ' s-cm-forecast';
    cell.textContent = empty ? String(STATE_LABELS.FORECAST) : `${STATE_LABELS.FORECAST} ${won(row.commission)}`;
  } else {
    cell.className += ' s-cm-wait';
    cell.textContent = STATE_LABELS[row.state ?? ''] || '';
  }
  return cell;
}

function rateCell(row: Row, editable: boolean): HTMLTableCellElement {
  const cell = td('s-ops-num');
  if (row.deal_type === 'MANUAL' && editable) {
    cell.append(numberInput(row, 'rate_override_bp', '요율(%)'), ' %');
  } else if (row.rate_bp !== null && row.rate_bp !== undefined) {
    cell.textContent = `${ratePct(row.rate_bp)}%`;
  } else {
    cell.className += ' s-cm-dim';
    cell.textContent = '—';
  }
  cell.setAttribute('data-settlement-cm-cell', 'rate_override_bp');
  return cell;
}

function selfEditCell(row: Row): HTMLTableCellElement {
  const cell = td('');
  const edits = row.self_edits || [];
  if (!edits.length) return cell;
  const lines = edits.map((edit) =>
    make('li', '', `${SELF_EDIT_LABELS[edit.field] || '값을'} ${shortDay(edit.at)}에 바꿨어요`));
  cell.append(make('details', 's-cm-self', [make('summary', '', '본인 수정'), make('ul', '', lines)]));
  return cell;
}

/** 실측일 기준은 시공일도 옆에 보인다. 머리 칸은 위 줄 조작을 맞출 때 같이 켠다. */
function dateCells(row: Row, editable: boolean): HTMLTableCellElement[] {
  const first = td('', (editable ? row.construction_date : row.measurement_date) || '—');
  return editable ? [first] : [first, td('', row.construction_date || '—')];
}

function productCell(tab: Tab, row: Row): HTMLTableCellElement {
  const cell = td('s-cm-product');
  const text = make('span', 's-cm-product-text', String(row.product_summary || '—'));
  if (row.product_summary) text.title = row.product_summary;
  cell.append(text);
  const drawings = tab.parts.peek.button(row);
  if (drawings) cell.append(drawings);
  return cell;
}

function costCell(row: Row, editable: boolean): HTMLTableCellElement {
  const cell = td('s-ops-num s-cm-fold');
  cell.setAttribute('data-settlement-cm-cell', 'install_cost');
  if (editable) cell.append(numberInput(row, 'install_cost', '시공비'));
  else cell.textContent = won(row.install_cost);
  return cell;
}

function deductionCell(row: Row, editable: boolean): HTMLTableCellElement {
  const cell = td('s-ops-num s-cm-fold');
  const total = won(row.deduction_total || 0);
  if (!editable) {
    cell.textContent = total;
    return cell;
  }
  const button = make('button', 's-cm-ded-btn', total);
  button.type = 'button';
  button.setAttribute('data-settlement-cm-ded', String(row.order_id));
  button.setAttribute('aria-label', '차감 보기 · 넣기');
  cell.append(button);
  return cell;
}

/** 시공 완료 기준일 때만 입력 칸과 차감 단추가 있다. 실측일 기준은 읽기만 한다. */
export function rowElement(tab: Tab, row: Row): HTMLTableRowElement {
  const editable = tab.state.basis === 'completion';
  const line = make('tr');
  line.setAttribute('data-settlement-cm-row', String(row.order_id));
  const customer = td('');
  customer.append(orderLink(row.order_id, row.customer_name));
  line.append(...dateCells(row, editable), customer, productCell(tab, row));
  if (String(tab.state.peekId || '') === String(row.order_id)) line.className = 's-cm-row--on';
  line.append(
    td('s-cm-fold', DEAL_LABELS[row.deal_type ?? ''] || ''), td('s-ops-num', won(row.shipping_price)),
    costCell(row, editable), deductionCell(row, editable), rateCell(row, editable),
    commissionCell(row), selfEditCell(row),
  );
  return line;
}
