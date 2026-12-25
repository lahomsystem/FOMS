/** 연 · 월 · 일 고르기 칸을 채운다. */

import { make } from '../dom';
import type { State, Tab } from '../state';
import { daysInMonth, shortDay, weekday } from '../words';

/** 이번 달에서 두 해 전 같은 달까지 고를 수 있다. */
const MONTHS_BACK = 24;
/** 시공비 자료가 있는 첫 해. */
const FIRST_YEAR = 2024;

const twoDigits = (value: number): string => String(value).padStart(2, '0');
const monthOf = (date: Date): string => `${date.getFullYear()}-${twoDigits(date.getMonth() + 1)}`;

export const thisMonth = (): string => monthOf(new Date());

/** 칸의 보기를 모두 바꾸고 하나를 고른다. */
function fill(box: HTMLSelectElement, choices: readonly (readonly [value: string, text: string])[], picked: string): void {
  box.textContent = '';
  for (const [value, text] of choices) {
    const option = make('option', '', text);
    option.value = value;
    box.append(option);
  }
  box.value = picked;
}

function monthChoice(month: string): [string, string] {
  return [month, `${month.slice(0, 4)}년 ${Number(month.slice(5))}월`];
}

function fillMonths({ boxes, state }: Tab): void {
  const now = new Date();
  const months = Array.from({ length: MONTHS_BACK + 1 }, (_, back) => monthOf(new Date(now.getFullYear(), now.getMonth() - back, 1)));
  if (!months.includes(state.month)) months.push(state.month);
  fill(boxes.month, months.map(monthChoice), state.month);
}

function fillYears({ boxes, state }: Tab): void {
  const shown = parseInt(state.year, 10);
  const last = Math.max(new Date().getFullYear(), shown || 0);
  const first = Math.min(FIRST_YEAR, shown || FIRST_YEAR);
  const years = Array.from({ length: last - first + 1 }, (_, back) => String(last - back));
  fill(boxes.year, years.map((year) => [year, `${year}년`] as const), state.year);
}

/** 연 · 월 칸을 채운다. 지금 보는 해와 달은 늘 넣는다. */
export function fillYearMonth(tab: Tab): void {
  fillMonths(tab);
  fillYears(tab);
}

/** 일한 사람이 있는 날만 보인다. 아직 모르면 그 달의 모든 날을 보인다. */
export function fillDays({ boxes, state }: Tab): void {
  const days = state.workDays.length
    ? [...state.workDays]
    : Array.from({ length: daysInMonth(state.month) }, (_, before) => `${state.month}-${twoDigits(before + 1)}`);
  if (state.day && !days.includes(state.day)) days.push(state.day);
  days.sort();
  fill(boxes.day, days.map((day) => [day, `${shortDay(day)} (${weekday(day)})`] as const), state.day);
}

/** 날짜로 보기를 켤 때 처음 고를 날. 오늘, 마지막으로 일한 날, 1일 차례로 고른다. */
export function defaultDay({ month, workDays }: State): string {
  const today = `${thisMonth()}-${twoDigits(new Date().getDate())}`;
  if (today.startsWith(month) && (!workDays.length || workDays.includes(today))) return today;
  return workDays[workDays.length - 1] ?? `${month}-01`;
}
