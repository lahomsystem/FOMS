/** 주문 한 줄 = 한 건인 수금 목록. */

import { find, make, setHidden } from '../lib/dom';
import { formatCount } from '../lib/money';
import { exactWon, monthDay, NAVER_STATUS, shortDay } from './model';
import type { Board, NaverSettlement, Row } from './model';
import { part } from './view';

const ELAPSED_STEPS = [
  { max: 7, style: 's-ops-b--e0' },
  { max: 30, style: 's-ops-b--e1' },
  { max: 60, style: 's-ops-b--e2' },
] as const;
const ELAPSED_WORST = 's-ops-b--e3';

function badge(style: string, text: string): HTMLSpanElement {
  return make('span', `s-ops-b ${style}`, text);
}

function dash(): HTMLSpanElement {
  return make('span', 's-ops-dash', '—');
}

function cell(content: Node): HTMLTableCellElement {
  return make('td', '', [content]);
}

function moneyCell(value: number | null | undefined, style = ''): HTMLTableCellElement {
  const text = exactWon(value);
  return make('td', style ? `s-ops-num ${style}` : 's-ops-num', text === null ? [dash()] : text);
}

function customerCell(row: Row): HTMLTableCellElement {
  return make('td', '', [
    make('span', 's-ops-cust-nm', row.customer_name || '-'),
    make('span', 's-ops-cust-no', `#${row.order_id}`),
  ]);
}

function channelCell(row: Row): HTMLTableCellElement {
  const external = String(row.channel || '') !== String(row.channel_label || '');
  return cell(badge(
    external ? 's-ops-b--ch-ext' : 's-ops-b--ch-normal', row.channel_label || row.channel || '-',
  ));
}

function depositCell(row: Row): HTMLTableCellElement {
  const text = exactWon(row.deposit);
  const confirmed = row.deposit_confirmed;
  return make('td', 's-ops-num', [
    text === null ? dash() : make('div', '', text),
    make(
      'div', `s-ops-subline ${confirmed ? 's-ops-subline--ok' : 's-ops-subline--warn'}`,
      confirmed ? '✓ 확인' : '미확인',
    ),
  ]);
}

/** 과입금은 0 보다 클 때만 금액을 적는다. */
function overpaidCell(row: Row): HTMLTableCellElement {
  if ((row.overpaid || 0) > 0) return make('td', 's-ops-num s-ops-over', exactWon(row.overpaid) || '');
  return make('td', 's-ops-num', [dash()]);
}

function elapsedCell(row: Row): HTMLTableCellElement {
  const days = row.elapsed_days;
  if (days === null || days === undefined) return cell(dash());
  if (row.paid) return cell(badge('s-ops-b--paid', '입금 완료'));
  const step = ELAPSED_STEPS.find((candidate) => days <= candidate.max);
  const chip = badge(step ? step.style : ELAPSED_WORST, `${formatCount(days)}일`);
  if (row.aging_label) chip.title = `완료 후 ${row.aging_label}`;
  return cell(chip);
}

function cashCell(row: Row): HTMLTableCellElement {
  if (row.cash_receipt_state === 'issued') return cell(badge('s-ops-b--cash-ok', '발행됨'));
  if (row.cash_receipt_state === 'requested') return cell(badge('s-ops-b--cash-req', '요청 · 미발행'));
  return cell(dash());
}

function settlementCell(row: Row): HTMLTableCellElement {
  return cell(badge(
    row.settlement_issued ? 's-ops-b--settle-ok' : 's-ops-b--settle-wait',
    row.settlement_issued ? '청구완료' : '대기',
  ));
}

/** 네이버 정산액과 출고가를 나란히 적는다. 다르면 눈에 띄게 한다. */
function naverAmountLine(row: Row, settlement: NaverSettlement): HTMLDivElement | null {
  const paid = settlement.pay_settle_amount;
  if (typeof paid !== 'number') return null;
  const shipping = typeof row.shipping_price === 'number' ? row.shipping_price : null;
  const differs = shipping === null || shipping !== paid;
  const line = make(
    'div', differs ? 's-ch-ops-nv-amt s-ops-naver--diff' : 's-ch-ops-nv-amt',
    `정산 ₩${exactWon(paid)} · 출고가 ${shipping === null ? '—' : `₩${exactWon(shipping)}`}`,
  );
  if (differs) line.title = '정산액과 출고가가 다릅니다';
  return line;
}

function naverCell(row: Row): HTMLTableCellElement {
  const settlement = row.naver_settlement;
  const status = settlement && NAVER_STATUS[settlement.status || ''];
  if (!settlement || !status) return cell(dash());
  const chip = make('span', `s-ch-ops-nv ${status.style}`, status.text);
  const iso = settlement.status === 'SETTLED' ? settlement.settle_complete_date : settlement.settle_expect_date;
  const day = monthDay(iso);
  const td = cell(chip);
  if (day) {
    chip.append(make('span', 's-ch-ops-nv-date', day));
    td.title = String(iso);
  }
  const amount = naverAmountLine(row, settlement);
  if (amount) td.append(amount);
  return td;
}

function actionButton(style: string, label: string, mark: string, orderId: Row['order_id']): HTMLButtonElement {
  const button = make('button', style, label);
  button.type = 'button';
  button.setAttribute(mark, String(orderId));
  return button;
}

function actionCell(row: Row): HTMLTableCellElement {
  const actions = make('div', 's-ops-actions');
  if (!row.paid && typeof row.balance === 'number' && row.balance > 0) {
    actions.append(actionButton(
      's-ops-btn s-ops-btn--xs s-ops-btn--primary', '입금 확인', 'data-settlement-ops-confirm', row.order_id,
    ));
  }
  if (!row.settlement_issued) {
    actions.append(actionButton('s-ops-btn s-ops-btn--xs', '정산 청구', 'data-settlement-ops-issue', row.order_id));
  }
  if (!actions.childElementCount) actions.append(dash());
  return cell(actions);
}

function orderRow(row: Row, worstAging: string, showChannelColumn: boolean): HTMLTableRowElement {
  const line = make('tr', '', [
    customerCell(row),
    channelCell(row),
    make('td', '', shortDay(row.completion_date)),
    moneyCell(row.shipping_price),
    depositCell(row),
    moneyCell(row.balance, row.paid ? 's-ops-balance s-ops-balance--paid' : 's-ops-balance'),
    overpaidCell(row),
    elapsedCell(row),
    cashCell(row),
    settlementCell(row),
    ...(showChannelColumn ? [naverCell(row)] : []),
    actionCell(row),
  ]);
  line.setAttribute('data-settlement-ops-row', String(row.order_id));
  if (row.receivable && worstAging && row.aging === worstAging) line.classList.add('s-ops-row--overdue');
  return line;
}

export function renderRows(board: Board): void {
  const body = part(board.root, 'rows');
  if (!body) return;
  body.replaceChildren();
  const rows = board.data?.rows || [];
  setHidden(find(board.root, '[data-settlement-ops-empty="rows"]'), rows.length > 0);
  setHidden(part(board.root, 'gridwrap'), rows.length === 0);
  // 가장 오래 묵은 구간의 미수 줄은 바탕색으로 짚어 준다.
  const options = board.data?.aging_options || [];
  const worst = options[options.length - 1]?.code || '';
  body.append(...rows.map((row) => orderRow(row, worst, board.showChannelColumn)));
}
