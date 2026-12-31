/** 지사 내역 창의 실측 줄과 운영비용 줄. */

import { add, chip, make, orderLink } from '../dom';
import type { Child } from '../dom';
import { editedNote } from '../panel/edited';
import { dateCell, smallText, textButton } from '../panel/small-table';
import { canWrite } from '../state';
import type { Tab } from '../state';
import type { Person } from '../types';
import { monthLabel, won } from '../words';
import { openMeasure } from './measure-dialogs';
import { openMonthly } from './monthly-dialog';
import type { Branch, Measure, MeasureRule } from './types';

const WAIT_TIP = '금액이 정해지면 합계에 들어갑니다.';
/** 금액을 넣어야 합계에 들어가는 줄. */
const WAITING: readonly Measure['status'][] = ['no_origin', 'no_distance', 'moved'];

/** 거리 설명. "85.6km · 80km 이상, 기본 금액"처럼 쓴다. 직접 넣은 금액은 거리로 셈하지 않아 그렇게 적는다. */
export function kmText({ mode, km, step }: Measure, rule: MeasureRule | null | undefined): string {
  if (mode === 'off') return '주지 않기로 했습니다';
  if (mode === 'amt') return '금액을 직접 넣었습니다';
  if (km === null || km === undefined || !rule) return '';
  const text = `${Number(km).toFixed(1)}km · ${rule.free_km}km `;
  if (Math.floor(Number(km)) < rule.free_km) return `${text}미만`;
  return `${text}이상, 기본 ${Number(step) ? `+ ${won(step)}` : '금액'}`;
}

function stateChip({ status, distance_reason: reason }: Measure): HTMLElement | null {
  switch (status) {
    case 'no_origin': return chip('거점 주소 필요', 'warn', WAIT_TIP);
    case 'no_distance': return chip('거리 확인 필요', 'warn', reason || WAIT_TIP);
    case 'before': return chip('실측 예정', 'info', '실측하는 날이 지나면 합계에 들어갑니다.');
    case 'moved': return chip('실측일이나 담당자가 바뀜', 'org', '고친 뒤에 주문의 실측일이나 담당자가 바뀌어 합계에서 뺐습니다. 금액을 눌러 확인해 주세요.');
    default: return null;
  }
}

function chipsOf(measure: Measure): HTMLElement[] {
  const { cancelled, trashed, same_house: sameHouse, same_order: sameOrder, added, mode } = measure;
  return [
    stateChip(measure),
    cancelled && chip('취소된 주문', 'vio', '취소된 주문이지만 실측일이 지나 실측비를 넣었습니다. 다녀오지 않았으면 금액을 눌러 [이 집은 주지 않기]를 골라 주세요.'),
    trashed && chip('휴지통 주문', 'org', '실측한 뒤에 지운 주문입니다.'),
    sameHouse && chip('같은 날 같은 집', 'org', '같은 날 같은 주소로 주문이 둘 이상입니다. 한 번만 드릴지 확인해 주세요.'),
    sameOrder && chip('실측일이 둘 이상', 'org', '이 주문에는 실측일이 둘 이상 적혀 있어 날마다 한 번씩 셌습니다. 한 번만 다녀왔으면 금액을 눌러 [이 집은 주지 않기]를 골라 주세요.'),
    added && chip('직접 더한 실측', 'manual'),
    mode && !added && chip('직접 고침', 'edit'),
  ].filter((node) => node instanceof HTMLElement);
}

function measureCell(measure: Measure, rule: Branch['rule']): HTMLTableCellElement {
  const text = measure.status === 'ok' ? kmText(measure, rule) : '';
  const chips = chipsOf(measure);
  return add(make('td'),
    text && make('div', '', text) || null,
    chips.length ? add(make('div', 's-ipp-chiprow'), ...chips.flatMap((node) => [node, ' '])) : null,
    editedNote([{ record: measure.record, what: measure.added ? '더함' : '실측비 고침' }]));
}

/** 고칠 수 있으면 누르는 금액, 아니면 글이다. */
function amountCell(tab: Tab, text: string, label: string, open: (() => void) | null): HTMLTableCellElement {
  const cell = make('td', 's-ipp-num');
  if (!open || !canWrite(tab, null)) return add(cell, make('span', 's-ipp-amt', text));
  const button = textButton('s-ipp-amtlink', text, open);
  button.setAttribute('aria-label', label);
  return add(cell, button);
}

/** 내역 표의 한 줄. 자수 · 추가 · 운임은 비우고, 체크 칸이 있는 표면 맨 앞에 빈칸을 둔다. */
interface RowCells {
  date: HTMLElement;
  who: HTMLElement;
  what: HTMLElement;
  amount: HTMLElement;
  total: string;
}

function branchRow(className: string, hasTicks: boolean, { date, who, what, amount, total }: RowCells): HTMLTableRowElement {
  const none = (): HTMLElement => make('td', 's-ipb-none');
  return add(make('tr', className), hasTicks && make('td', 's-ipt-cell'), date, who, what,
    make('td', 's-ipp-num s-ipb-none', '—'), amount, none(), none(), make('td', 's-ipp-num s-ipp-tot', total));
}

function amountText({ status, amount }: Measure): string {
  if (status === 'before') return '실측 전';
  return WAITING.includes(status) ? '금액 넣기' : won(amount);
}

export function measureRow(tab: Tab, person: Person, measure: Measure, hasTicks: boolean): HTMLTableRowElement {
  const { status, order_id: order, customer_name: name, address, day, amount } = measure;
  const isBefore = status === 'before';
  const className = `s-ipb-row${WAITING.includes(status) ? ' is-warn' : ''}${isBefore ? ' is-off' : ''}`;
  const row = branchRow(className, hasTicks, {
    date: add(dateCell(day), chip('실측', 'teal')),
    who: add(make('td'), orderLink(order, 's-ipp-oid'), smallText(name || '—'), smallText(address || '—')),
    what: measureCell(measure, person.branch?.rule),
    amount: amountCell(tab, amountText(measure), `${name || `주문 ${order}`} 실측비 고치기`, isBefore ? null : () => openMeasure(tab, person, measure)),
    total: amount === null || amount === undefined ? '' : won(amount),
  });
  row.setAttribute('data-ipb-measure', `${order}|${day}`);
  return row;
}

function monthlyNote(fee: Branch['monthly']): Child[] {
  if (fee?.entry_id) return [chip('이 달만 고침', 'edit'), editedNote([{ record: fee.record, what: '운영비용 고침' }])];
  return [make('div', '', fee ? '정한 금액 그대로' : '아직 정하지 않았습니다'), fee?.reason ? smallText(fee.reason) : null];
}

export function monthlyRow(tab: Tab, person: Person, hasTicks: boolean): HTMLTableRowElement {
  const fee = person.branch?.monthly;
  return branchRow('s-ipb-row is-fee', hasTicks, {
    date: add(make('td', 's-ipp-date'), make('b', '', monthLabel(tab.state.month)), add(make('div'), chip('운영비용', 'vio'))),
    who: add(make('td'), '달마다 한 번'),
    what: add(make('td'), ...monthlyNote(fee)),
    amount: amountCell(tab, fee ? won(fee.amount) : '금액 넣기', '운영비용 고치기', () => openMonthly(tab, person)),
    total: fee ? won(fee.amount) : '',
  });
}
