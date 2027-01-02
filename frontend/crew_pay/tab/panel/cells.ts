/** 내역 표의 날짜, 주문, 제품, 자수, 추가, 합계 칸. */

import { add, chip, make, orderLink } from '../dom';
import { openExtra } from '../entries/extra';
import { openExtraFix, openExtraRemove } from '../entries/extra-fix';
import type { ExtraTarget } from '../entries/extra-form';
import type { ExtraLine } from '../entries/types';
import type { Amount, DayLine } from '../line-types';
import { canWrite } from '../state';
import type { Tab } from '../state';
import type { Day, Person } from '../types';
import { units, unitsExact, won } from '../words';
import { chipRow } from './as-cell';
import { pickMarks } from './picks';
import { remakeMarks } from './remake';
import { dateCell, smallText, textButton } from './small-table';

const SVG = 'http://www.w3.org/2000/svg';

/** 하루의 첫 줄에만 날짜와 그날 자수를 적는다. */
export function dayCell({ day, units: dayUnits }: Day, isFirst: boolean): HTMLTableCellElement {
  return isFirst ? add(dateCell(day), smallText(`그날 ${units(dayUnits)}자`)) : make('td', 's-ipp-date');
}

function doneMark(): HTMLSpanElement {
  const icon = document.createElementNS(SVG, 'svg');
  icon.setAttribute('viewBox', '0 0 16 16');
  icon.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS(SVG, 'path');
  path.setAttribute('d', 'M3 8.5 6.5 12 13 4.5');
  const mark = add(make('span', 's-ipp-done'), add(icon, path), make('span', 's-ipp-sr', '시공 끝'));
  mark.title = '기사님이 시공 끝을 눌렀습니다';
  return mark;
}

export function orderCell({ order_id: orderId, customer_name: customer, done, address }: DayLine): HTMLTableCellElement {
  if (!orderId) return add(make('td'), make('span', 's-ipp-oid', '—'));
  return add(make('td'),
    orderLink(orderId, 's-ipp-oid'),
    add(smallText(customer || '—'), !!done && doneMark()),
    smallText(address || '—'));
}

export function itemCell(tab: Tab, person: Person, day: string, line: DayLine): HTMLTableCellElement {
  const { item_name: name, category, regional, with_outsource: withOutsource, name_split: isSplit, checks = [] } = line;
  const warnings = [
    withOutsource && chip('외주와 같이 한 품목', 'vio', '외주 기사님과 함께 한 품목입니다.'),
    isSplit && chip('이름을 나눠 읽음', 'vio'),
    ...checks.map((reason) => chip(reason, 'warn')),
  ];
  return add(make('td'),
    make('div', '', name || '(이름 없음)'),
    chipRow([
      chip(category || '분류 없음', category ? 'info' : 'bad'),
      regional && chip('지방 상차', 'org', '지방 상차 주문도 시공비에 넣습니다.'),
    ]),
    warnings.some(Boolean) && chipRow(warnings),
    remakeMarks(person, day, line),
    ...pickMarks(tab, person, day, line));
}

/** 나누기 전 자수와 사람 수. 자수를 고쳤으면 고친 뒤의 것이고, 그것을 모르면 나눈 글을 적지 않도록 한 사람으로 본다. */
function splitOf({ share, item_units: whole, units_overridden: isFixed, shared_units: shared, shared_people: mates }: DayLine): [Amount, number] {
  if (shared !== undefined) return [shared, Number(mates)];
  return [whole, !isFixed && Number(share) > 0 ? Math.round(Number(whole) / Number(share)) : 1];
}

/** 자수와 그 값을 계산한 근거. 여럿이 했으면 나누기 전 자수도 적는다. */
export function unitsCell(line: DayLine): HTMLTableCellElement {
  const { units: own, price_label: label, unit_price: price, remake_half: isHalf } = line;
  const [whole, people] = splitOf(line);
  const priceText = price === null || price === undefined ? '1자 단가 없음' : `× ${won(price)}`;
  return add(make('td', 's-ipp-num'),
    make('div', '', `${unitsExact(own)}자`),
    people > 1 && make('span', 's-ipp-small s-ipp-split', `${unitsExact(whole)}자를 ${people}명이 나눔`),
    smallText(`${label || priceText}${isHalf ? ' · 재시공이라 절반' : ''}`));
}

const nameOfExtra = ({ label }: ExtraLine): string => label || '추가 금액';

/** 줄의 주문이 아닌 다른 주문에 넣은 금액이면 주문 번호도 적는다. */
function extraText(extra: ExtraLine, target: ExtraTarget): string {
  const { qty, order_id: orderId } = extra;
  const count = qty === null || qty === undefined || qty === '' ? '' : ` ×${Number(qty)}`;
  const order = orderId && orderId !== target.order_id ? ` · 주문 #${orderId}` : '';
  return `${nameOfExtra(extra)}${count}${order} · `;
}

function extraRow(tab: Tab, person: Person, day: string, extra: ExtraLine, target: ExtraTarget): HTMLSpanElement {
  const { amount, split, reason } = extra;
  const name = nameOfExtra(extra);
  const isOpen = canWrite(tab, day) && !!extra.entry_id;
  const money = isOpen ? textButton('s-ipp-amtlink', won(amount), () => openExtraFix(tab, person, day, extra, target)) : make('span', '', won(amount));
  if (isOpen) money.setAttribute('aria-label', `${name} ${won(amount)}원 고치기`);
  const row = add(make('span', 's-ipp-xline', extraText(extra, target)), money);
  if (isOpen) {
    const remove = textButton('s-ipp-addbtn s-ipp-xdel', '빼기', () => openExtraRemove(tab, person, day, extra));
    remove.setAttribute('aria-label', `${name} ${won(amount)}원 빼기`);
    add(row, ' ', remove);
  }
  if (Number(split?.people) > 1) add(row, ' ', make('span', 's-ipp-small s-ipp-split', `${won(split?.total)}원을 ${split?.people}명이 나눔`));
  if (reason) add(row, ' ', smallText(reason));
  return row;
}

export function extraCell(tab: Tab, person: Person, day: string, extras: readonly ExtraLine[], target: ExtraTarget): HTMLTableCellElement {
  return add(make('td'),
    ...extras.map((extra) => extraRow(tab, person, day, extra, target)),
    canWrite(tab, day) && textButton('s-ipp-addbtn', '+ 추가', () => { void openExtra(tab, person, day, target); }));
}

/** 줄 합계. 줄에 합계가 없으면 첫 줄에 하루 합계를 보인다. */
export function totalCell(line: DayLine, day: Day, isFirst: boolean): HTMLTableCellElement {
  const total = line.total ?? (isFirst ? day.total : null);
  return make('td', 's-ipp-num s-ipp-tot', total === null || total === undefined ? '' : won(total));
}
