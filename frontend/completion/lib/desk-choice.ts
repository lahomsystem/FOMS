/** PC 세 칸에서 고른 것(날짜 · 찾는 말 · AS 걸러 보기 · 고른 집)과, 그에 따라 칸마다 보일 집. */
import { isInDay } from './dates';
import { doneOrders, findOrder, findVisit, finishedRows, isVisitId, openAsOrders, remakeOrders } from './lists';
import { asDay, doneDay, isAsDone, isAsOpen } from './orders';
import { state } from './state';
import type { Order, PhotoKind, Row } from './types';

/** AS 칸에 한 번에 보이는 줄 수. */
export const PAGE = 20;
export type AsFilter = 'all' | 'set' | 'remake';

export const desk = {
  day: 'all',
  /** 고른 줄. 주문은 숫자, 방문 기록은 글자 번호다. */
  selected: null as number | string | null,
  /** 어느 칸에서 골랐나. 같은 집이 두 칸에 있으면 완료 칸은 시공 사진, AS 칸은 AS 사진을 보인다. */
  kind: null as PhotoKind | null,
  /** 알림으로 연 집. 두 칸에 없어도 자세히 칸에 둔다. */
  pinned: null as number | null,
  query: '',
  asFilter: 'all' as AsFilter,
  asShown: PAGE,
};

export function searchWord(): string {
  return desk.query.trim().toLowerCase();
}

function matches(row: Row): boolean {
  const word = searchWord();
  const id = row.isVisit ? row.order_id : row.id;
  return !word || String(row.customer_name || '').toLowerCase().includes(word)
    || String(id).includes(word.replace(/^#/, ''));
}

/** 찾는 말이 있으면 날짜와 상관없이 불러온 것 모두에서 찾는다. */
export function doneRows(): Row[] {
  return searchWord() ? finishedRows('').filter(matches) : finishedRows(desk.day);
}

/** 방문이 잡힌 날, 끝난 날, 방문 날짜가 없으면 접수한 날에 보인다. */
export function asOrders(): Order[] {
  const onDay = (iso: string) => Boolean(searchWord()) || isInDay(iso, desk.day, state.today);
  const open = openAsOrders().filter((order) => onDay(asDay(order)));
  const done = doneOrders().filter((order) => isAsDone(order) && onDay(doneDay(order)));
  return [...open, ...done].filter(matches);
}

export function filterAs(orders: readonly Order[], filter: AsFilter): Order[] {
  if (filter === 'remake') return remakeOrders().filter(matches);
  return orders.filter((order) => filter === 'all' || isAsOpen(order));
}

export function kindFromStatus(order: Order): PhotoKind {
  return isAsOpen(order) ? 'as' : 'construction';
}

export function kindInAsBox(order: Order): PhotoKind {
  return isAsOpen(order) || isAsDone(order) ? 'as' : 'construction';
}

/** 고른 집이 두 칸에 더 없으면 맨 앞 줄을 고른다. */
export function keepSelection(rows: readonly Row[], orders: readonly Order[]): void {
  if (desk.pinned && desk.pinned === desk.selected) return;
  const picks = [
    ...rows.map((row) => ({ row, kind: 'construction' as PhotoKind })),
    ...orders.map((order) => ({ row: order, kind: kindInAsBox(order) })),
  ];
  const isShown = picks.some(({ row, kind }) => row.id === desk.selected
    && (row.isVisit || kind === (desk.kind || kindFromStatus(row))));
  if (isShown) return;
  const first = picks[0];
  desk.selected = first ? first.row.id : null;
  desk.kind = first && !first.row.isVisit ? first.kind : null;
}

export function selectedRow(): Row | null {
  if (!desk.selected) return null;
  return isVisitId(desk.selected) ? findVisit(desk.selected) : findOrder(desk.selected);
}
