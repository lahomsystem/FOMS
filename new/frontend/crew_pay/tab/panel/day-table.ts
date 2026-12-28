/** 한 사람의 내역 표. 하루 묶음의 첫 줄에만 날짜, 채움, 운임이 붙는다. */

import { add, make } from '../dom';
import type { ExtraLine } from '../entries/types';
import type { DayLine } from '../line-types';
import type { Tab } from '../state';
import type { Day, Person } from '../types';
import { asProductCell } from './as-cell';
import { dayCell, extraCell, itemCell, orderCell, totalCell, unitsCell } from './cells';
import { clearedOf, clearedRow } from './cleared';
import { freightCell } from './freight-cell';
import { workCell } from './money-cells';
import type { TableRow } from './money-cells';
import { pendingProductCell, pendingUnitsCell, withPending } from './pending';
import { remakeProductCell, withRemakes } from './remake-line';
import { COLUMNS, headedTable, smallText } from './small-table';
import { markItemLine } from './ticks';

/** 직접 넣은 줄만 있는 날은 그 줄을 따로 끼우므로 비워 둔다. */
function rowsOf(day: Day): TableRow[] {
  const { lines = [], as_lines: visits = [], manuals = [], extras = [] } = day;
  const rows = withRemakes(day, withPending(day, [
    ...lines.map((line) => ({ kind: 'line' as const, line })),
    ...visits.map((line) => ({ kind: 'as' as const, line })),
  ]));
  if (rows.length || (manuals.length && !extras.length)) return rows;
  return [{ kind: 'day', line: {} }];
}

const itemRefOf = (row: TableRow): string | null | undefined => row.kind === 'line' ? row.line.item_ref : null;

/** 추가 금액을 붙일 줄의 번째. 같은 품목, 같은 주문, 그날 첫 줄 차례로 찾는다. */
function placeOf({ item_ref: itemRef, order_id: orderId }: ExtraLine, rows: readonly TableRow[]): number {
  const sameItem = itemRef ? rows.findIndex((row) => (row.line.order_id || null) === orderId && itemRefOf(row) === itemRef) : -1;
  if (sameItem >= 0) return sameItem;
  return orderId ? Math.max(0, rows.findIndex((row) => row.line.order_id === orderId)) : 0;
}

function productCell(tab: Tab, person: Person, day: string, row: TableRow): HTMLTableCellElement {
  switch (row.kind) {
    case 'line': return itemCell(tab, person, day, row.line);
    case 'as': return asProductCell(tab, day, row.line);
    case 'pending': return pendingProductCell(row.line);
    case 'remake': return remakeProductCell(row.line);
    default: return add(make('td'), smallText('품목 줄 없음'));
  }
}

function amountCell(tab: Tab, day: string, row: TableRow): HTMLTableCellElement {
  if (row.kind === 'line') return unitsCell(row.line);
  return row.kind === 'pending' ? pendingUnitsCell(tab, day, row.line) : make('td', 's-ipp-num', '—');
}

function rowClass({ kind, line }: TableRow, isFirst: boolean): string {
  const { checks = [] }: DayLine = line;
  const isMarked = kind === 'pending' || kind === 'remake';
  return `s-ipp-row${isFirst ? ' is-dstart' : ''}${checks.length ? ' is-warn' : ''}${isMarked ? ` is-${kind}` : ''}`;
}

function tableRow(tab: Tab, person: Person, day: Day, row: TableRow, isFirst: boolean, extras: readonly ExtraLine[]): HTMLTableRowElement {
  const line: DayLine = row.line;
  const target = {
    order_id: line.order_id || null, item_ref: itemRefOf(row), item_name: line.item_name || null, customer_name: line.customer_name || '',
    co_workers: row.kind === 'line' ? row.line.co_workers ?? [] : [],
  };
  const hidesExtra = row.kind === 'pending' && !isFirst && !extras.length;
  const node = add(make('tr', rowClass(row, isFirst)),
    dayCell(day, isFirst), orderCell(line), productCell(tab, person, day.day, row), amountCell(tab, day.day, row),
    workCell(tab, person, day, row, isFirst),
    hidesExtra ? make('td') : extraCell(tab, person, day.day, extras, target),
    isFirst ? freightCell(tab, person, day) : make('td', 's-ipp-num'),
    totalCell(line, day, isFirst));
  if (row.kind === 'line') markItemLine(node, day.day, row.line);
  return node;
}

function dayRows(tab: Tab, person: Person, day: Day): HTMLTableRowElement[] {
  const rows = rowsOf(day);
  const placed = (day.extras ?? []).map((extra) => ({ extra, at: placeOf(extra, rows) }));
  return rows.map((row, at) => tableRow(tab, person, day, row, at === 0,
    placed.filter((one) => one.at === at).map(({ extra }) => extra)));
}

/** 뺀 품목은 제 날의 끝에, 일한 줄이 없는 날의 것은 그다음 날 앞에 끼운다. 보일 줄이 없으면 null 이다. */
export function dayTable(tab: Tab, person: Person): HTMLTableElement | null {
  const { days = [] } = person;
  const cleared = clearedOf(tab, person);
  if (!days.length && !cleared.length) return null;
  const takeCleared = (isWanted: (day: string) => boolean) => {
    const last = cleared.findIndex(({ day }) => !isWanted(day));
    return cleared.splice(0, last < 0 ? cleared.length : last).map((line) => clearedRow(tab, person, line, COLUMNS.length));
  };
  const rows = days.flatMap((day) => [
    ...takeCleared((other) => other < day.day), ...dayRows(tab, person, day), ...takeCleared((other) => other === day.day),
  ]);
  return add(headedTable('s-ipp-det'), add(make('tbody'), ...rows, ...takeCleared(() => true)));
}
