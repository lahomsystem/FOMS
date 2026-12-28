/** 문의가 가리키는 품목을 내역 표의 줄과 서버 자료에서 찾는다. */

import type { DayLine } from '../line-types';
import type { InquiryTarget, Person } from '../types';
import { shortDay } from '../words';

export interface FoundLine {
  day: string;
  line: DayLine;
}

const startsDay = (row: Element): boolean => row.classList.contains('is-dstart');

function rowsOfDay(rows: readonly HTMLTableRowElement[], date: string): HTMLTableRowElement[] {
  const start = rows.findIndex((row) => startsDay(row) && row.querySelector('td.s-ipp-date b')?.textContent === date);
  if (start < 0) return [];
  const next = rows.findIndex((row, at) => at > start && startsDay(row));
  return rows.slice(start, next < 0 ? rows.length : next);
}

/** 조건에 맞는 줄만 남긴다. 하나도 없으면 그대로 둔다. */
function narrow<T>(items: T[], fits: (item: T) => boolean): T[] {
  const fitting = items.filter(fits);
  return fitting.length ? fitting : items;
}

/** 문의한 품목의 표 줄. 품목을 못 찾으면 그날 첫 줄이고, 그날이 표에 없으면 null 이다. */
export function findRow(table: HTMLElement, { day, order_id, item_name }: InquiryTarget): HTMLTableRowElement | null {
  let rows = rowsOfDay(Array.from(table.querySelectorAll<HTMLTableRowElement>('tr.s-ipp-row')), shortDay(day));
  if (order_id) rows = narrow(rows, (row) => !!row.querySelector(`a[href^="/edit/${encodeURIComponent(order_id)}?"]`));
  if (item_name) rows = narrow(rows, (row) => (row.textContent ?? '').includes(item_name));
  return rows[0] ?? null;
}

/** 문의한 품목의 자료. 품목 번호, 주문 번호, 품목 이름 차례로 맞춰 본다. */
export function findLine(person: Person, { day, order_id, item_ref, item_name }: InquiryTarget): FoundLine | null {
  const lines = (person.days ?? []).filter((one) => one.day === day)
    .flatMap((one) => (one.lines ?? []).map((line) => ({ day: one.day, line })));
  if (!order_id && !item_name) return lines.length === 1 ? lines[0] ?? null : null;
  const sameOrder = lines.filter(({ line }) => order_id && line.order_id === order_id);
  return sameOrder.find(({ line }) => item_ref && line.item_ref === item_ref)
    ?? sameOrder[0]
    ?? lines.find(({ line }) => item_name && line.item_name === item_name)
    ?? null;
}
