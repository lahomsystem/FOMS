/** 불러온 주문에서 화면의 묶음마다 보일 줄을 고른다. */
import { shiftIso } from '../../shell/dates';
import {
  byDoneDayDesc, constructionDay, datedByConstruction, doneDay, hasConstruction, isAsDone, isAsOpen, isConstructionDone, isDone,
  isRepeatedOnConstructionDay,
} from './orders';
import { state } from './state';
import type { Order, Row, Visit } from './types';

function allOrders(): Order[] {
  return state.orders.concat(state.older);
}

function allVisits(): Visit[] {
  return state.visits.concat(state.olderVisits);
}

export function findOrder(id: number | string | null): Order | null {
  const wanted = Number(id);
  return allOrders().find((order) => order.id === wanted) || null;
}

/** 방문 기록 번호는 'asv-' · 'wd-' 로 시작하는 글자라 주문 번호와 갈린다. */
export function isVisitId(id: number | string): id is string {
  return typeof id === 'string' && /^(asv|wd)-/.test(id);
}

export function findVisit(id: string | null): Visit | null {
  return allVisits().find((visit) => visit.id === id) || null;
}

export function doneOrders(): Order[] {
  return allOrders().filter(isDone).sort(byDoneDayDesc);
}

export function doneTodayOrders(): Order[] {
  return state.orders.filter((order) => doneDay(order) === state.today
    && (isDone(order) || hasConstruction(order) || (isAsOpen(order) && isConstructionDone(order))));
}

export function doneThisWeekOrders(): Order[] {
  return state.orders.filter((order) => isDone(order) && order.this_week);
}

export function openAsOrders(): Order[] {
  return state.orders.filter(isAsOpen);
}

export function asDoneThisWeek(): Order[] {
  return state.orders.filter((order) => isAsDone(order) && (order.this_week || doneDay(order) === state.today));
}

/** 재시공이 열린 집. 재방문 날이 빠른 차례, 날짜 없는 집은 뒤로. */
export function remakeOrders(): Order[] {
  const visitDay = (order: Order) => order.remake?.visit_date || '9999';
  return state.orders.filter((order) => order.remake)
    .sort((a, b) => visitDay(a).localeCompare(visitDay(b)) || b.id - a.id);
}

export function repeatedOnConstructionDay(): Order[] {
  return allOrders().filter(isRepeatedOnConstructionDay).map(datedByConstruction);
}

/** iso 가 고른 날에 드는가. 'all' 은 이번 주(월~일), 빈 값은 언제든. */
export function isInDay(iso: string | null | undefined, day: string, today: string): boolean {
  if (!day) return true;
  if (!iso) return false;
  if (day !== 'all') return iso === day;
  const monday = shiftIso(today, -((new Date(`${today}T00:00:00`).getDay() + 6) % 7));
  return iso >= monday && iso <= shiftIso(monday, 6);
}

export function visitsOn(day: string): Visit[] {
  return allVisits().filter((visit) => isInDay(visit.visit_date, day, state.today));
}

/** 시공 줄에 방문 줄을 합쳐 늦은 날부터 놓는다. 같은 날은 시공 줄이 먼저다. */
export function withVisits(rows: readonly Row[], day = ''): Row[] {
  return [...rows, ...visitsOn(day)].sort((a, b) => doneDay(b).localeCompare(doneDay(a)));
}

/** 완료 묶음. day 가 'all' 이면 이번 주, 빈 값이면 불러온 것 모두. */
export function finishedRows(day: string): Row[] {
  const onDay = (order: Order) => !day || (day === 'all' ? order.this_week : constructionDay(order) === day);
  const rows = allOrders().filter((order) => hasConstruction(order) && onDay(order)).map(datedByConstruction).sort(byDoneDayDesc);
  return withVisits(rows, day);
}

export function finishedCount(day: string): number {
  return allOrders().filter((order) => hasConstruction(order) && constructionDay(order) === day).length + visitsOn(day).length;
}

/** 고른 날이 처음 불러온 30일보다 앞이면 지난 것을 더 불러와야 한다. */
export function needsOlder(day: string): boolean {
  return !state.olderLoaded && day < shiftIso(state.today, -30);
}
