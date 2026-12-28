/** 내역 창의 날짜 표에 가불 줄과 직접 넣은 줄을 끼우는 도우미. */

import { add, make } from '../dom';
import { daysInMonth, shortDay, weekday } from '../words';

export const COLUMNS = ['날짜', '주문 · 고객', '제품', '자수', '시공비', '추가', '운임', '합계'];
const NUMBER_COLUMNS = ['자수', '시공비', '운임', '합계'];
/** 날짜 차례를 볼 때 견줄 줄. 하루의 첫 줄과, 이미 끼워 둔 줄이다. */
const DATED_ROWS = 'tr.is-dstart, tr.s-ipa-row, tr.s-ipm-row';
const KOREA_AHEAD_MS = 9 * 3600 * 1000;

export function koreanToday(): string {
  return new Date(Date.now() + KOREA_AHEAD_MS).toISOString().slice(0, 10);
}

/** 그 달에서 적을 수 있는 첫날과 마지막 날. 앞날은 빼되 아직 오지 않은 달이면 첫날만 남긴다. */
export function dayRange(month: string): { first: string; last: string } | null {
  if (!/^\d{4}-\d{2}$/.test(month)) return null;
  const first = `${month}-01`;
  const monthEnd = `${month}-${daysInMonth(month)}`;
  const today = koreanToday();
  const last = monthEnd < today ? monthEnd : today;
  return { first, last: last < first ? first : last };
}

export function smallText(text: string): HTMLSpanElement {
  return make('span', 's-ipp-small', text);
}

export function dateCell(day: string): HTMLTableCellElement {
  return add(make('td', 's-ipp-date'), make('b', '', shortDay(day)), smallText(`(${weekday(day)})`));
}

export function textButton(className: string, text: string, onClick: () => void): HTMLButtonElement {
  const button = make('button', className, text);
  button.type = 'button';
  button.addEventListener('click', onClick);
  return button;
}

/** 칸 이름만 있고 줄은 없는 내역 표. */
export function headedTable(className: string): HTMLTableElement {
  const columns = COLUMNS.map((_name, at) => make('col', `s-ipp-col${at + 1}`));
  const names = COLUMNS.map((name) => make('th', NUMBER_COLUMNS.includes(name) ? 's-ipp-num' : '', name));
  return add(make('table', className), add(make('colgroup'), ...columns), add(make('thead'), add(make('tr'), ...names)));
}

/** 내역이 하나도 없는 달에 쓰는 빈 표. 지난달 조정 상자가 있으면 그 앞에 둔다. */
function addEmptyTable(body: HTMLElement): HTMLTableElement {
  const table = add(headedTable('s-ipp-det s-ipa-tbl'), make('tbody'));
  body.insertBefore(table, body.querySelector('.s-ipp-adj'));
  return table;
}

/** 줄을 끼울 표의 몸통. 지난달 조정 표는 아니고, 내역 표가 없으면 빈 표를 만들어 준다. */
export function detailRows(body: HTMLElement): HTMLTableSectionElement {
  const table = body.querySelector<HTMLTableElement>('table.s-ipp-det:not(.s-ipp-adjtbl)') ?? addEmptyTable(body);
  return table.querySelector('tbody') ?? table.createTBody();
}

/** 그날보다 늦은 첫 줄 바로 앞에 끼운다. 늦은 줄이 없으면 맨 끝이다. */
export function placeRow(rows: HTMLElement, row: HTMLElement, day: string): void {
  const date = shortDay(day);
  const later = Array.from(rows.querySelectorAll(DATED_ROWS))
    .find((other) => (other.querySelector('td.s-ipp-date b')?.textContent ?? '') > date);
  rows.insertBefore(row, later ?? null);
}
