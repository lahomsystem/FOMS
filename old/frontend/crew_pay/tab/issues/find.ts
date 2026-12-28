/** 받아 둔 달 자료에서 확인할 것의 줄 · 날 · 현장을 찾는다. 거르기로 빠진 사람의 것은 찾지 못한다. */

import type { DayLine } from '../line-types';
import type { Tab } from '../state';
import type { Day, Person, Site } from '../types';
import type { Issue } from './types';

export type OrderId = string | number;

export interface FoundDay {
  person: Person;
  day: Day;
}

function* eachDay(tab: Tab): Generator<FoundDay> {
  for (const person of tab.state.data?.people ?? []) {
    for (const day of person.days ?? []) yield { person, day };
  }
}

function daysAt(tab: Tab, issue: Issue): FoundDay[] {
  return [...eachDay(tab)].filter(({ person, day }) => day.day === issue.day && (!issue.worker || person.worker === issue.worker));
}

function siteId(site: Site): OrderId | undefined {
  return site && typeof site === 'object' ? site.order_id : site;
}

/** 그 품목의 줄. 품목을 모르면 그 주문의 첫 줄이다. */
export function findLine(tab: Tab, issue: Issue): (FoundDay & { line: DayLine }) | null {
  for (const found of daysAt(tab, issue)) {
    const line = found.day.lines?.find((one) => one.order_id === issue.order_id && (!issue.item_ref || one.item_ref === issue.item_ref));
    if (line) return { ...found, line };
  }
  return null;
}

/** 그 사람의 그날. */
export function findDay(tab: Tab, issue: Issue): FoundDay | null {
  return [...eachDay(tab)].find(({ person, day }) => person.worker === issue.worker && day.day === issue.day) ?? null;
}

/** 그 사람이 그날 간 AS 가운데 이 주문의 줄. */
export function asLines(tab: Tab, issue: Issue): DayLine[] {
  return (findDay(tab, issue)?.day.as_lines ?? []).filter((line) => line.order_id === issue.order_id);
}

/** 고객과 주소가 적힌 줄. 고객과 주소는 주문의 것이라 다른 날의 줄에서 찾아도 된다. */
export function customerLine(tab: Tab, issue: Issue): DayLine {
  const named = (line: DayLine): boolean => Boolean(line.customer_name || line.address);
  const own = findLine(tab, issue)?.line;
  if (own && named(own)) return own;
  if (!issue.order_id) return {};
  return [...eachDay(tab)]
    .flatMap(({ day }) => [...day.lines ?? [], ...day.as_lines ?? []])
    .find((line) => line.order_id === issue.order_id && named(line)) ?? {};
}

/** 그날 그 현장에 간 사람들. */
export function workersAt(tab: Tab, issue: Issue): string[] {
  const there = [...eachDay(tab)].filter(({ day }) => day.day === issue.day
    && day.sites?.some((site) => String(siteId(site)) === String(issue.order_id)));
  return [...new Set(there.map(({ person }) => person.worker))];
}

/** 그 현장들 가운데 처음 나오는 주소. */
export function siteAddress(tab: Tab, ids: readonly OrderId[]): string {
  for (const { day } of eachDay(tab)) {
    for (const site of day.sites ?? []) {
      if (site && typeof site === 'object' && site.address && ids.some((id) => id === site.order_id)) return site.address;
    }
  }
  return '';
}

/** 거리를 다시 잴 현장. 이미 잰 곳은 빼고, 모두 쟀으면 모두 준다. */
export function sitesToMeasure(tab: Tab, issue: Issue): OrderId[] {
  const found = daysAt(tab, issue).flatMap(({ day }) => (day.sites ?? []).map(siteId));
  const ids = [...new Set([issue.order_id || null, ...found])].filter((id): id is OrderId => id !== null && id !== undefined);
  const distances = tab.state.data?.distances ?? {};
  const unmeasured = ids.filter((id) => (distances[id]?.km ?? null) === null);
  return unmeasured.length ? unmeasured : ids;
}
