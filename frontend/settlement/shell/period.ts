/**
 * 네 탭이 함께 쓰는 기간 바. 날짜 범위와 그래프 단위 · 비교 · 누적을 고른다.
 * 고른 기간은 화면 뿌리의 `data-settlement-date-range` 에 적고, 다른 탭의 스크립트가 그것을 지켜본다.
 */

import { closestTo, find, findAll } from '../lib/dom';

export type Granularity = 'day' | 'week' | 'month';

export interface Period {
  from: string;
  to: string;
  /** 고른 빠른 선택. 날짜를 직접 골랐으면 빈 글자다. */
  preset: string;
  granularity: Granularity;
  compare: boolean;
  cumulative: boolean;
}

export interface PeriodHandlers {
  /** 서버에서 다시 받아 와야 한다. */
  onReload: () => void;
  /** 받아 둔 숫자로 추이 차트만 다시 그리면 된다. */
  onRedraw: () => void;
}

// 서버도 같은 길이까지만 받는다.
const MAX_RANGE_DAYS = 366;
const DAY_MS = 86400000;
const DEFAULT_PRESET = 'this_month';
/** 빠른 선택마다 막대 수가 읽히는 단위. */
const PRESET_GRANULARITY: Record<string, Granularity> = {
  this_month: 'day', last_month: 'day', last_3_months: 'week', this_year: 'month',
};
const DATE_FIELDS = '[data-settlement-date-from], [data-settlement-date-to]';

const pad = (value: number): string => String(value).padStart(2, '0');
const yearOf = (day: string): number => Number(day.slice(0, 4));
const monthOf = (day: string): number => Number(day.slice(5, 7));
const dateOf = (day: string): number => Number(day.slice(8, 10));

/** 그 달의 마지막 날. 달은 1부터 센다. */
function lastDateOf(year: number, month: number): number {
  return new Date(Date.UTC(year, month, 0)).getUTCDate();
}

export function isDay(text: string | null | undefined): text is string {
  if (!text || !/^\d{4}-\d{2}-\d{2}$/.test(text)) return false;
  const month = monthOf(text);
  const date = dateOf(text);
  return month >= 1 && month <= 12 && date >= 1 && date <= lastDateOf(yearOf(text), month);
}

/** 한국 시각의 한 부분을 적는다. 시간대를 모르는 브라우저면 null 이다. */
function formatInKorea(locale: string, parts: Intl.DateTimeFormatOptions): string | null {
  try {
    return new Intl.DateTimeFormat(locale, { timeZone: 'Asia/Seoul', ...parts }).format(new Date());
  } catch {
    return null;
  }
}

function koreanToday(): string | null {
  const text = formatInKorea('en-CA', { year: 'numeric', month: '2-digit', day: '2-digit' });
  return isDay(text) ? text : null;
}

/** 오늘. 한국 날짜를 알 수 없으면 기기 달력을 따른다. */
function today(): string {
  const now = new Date();
  return koreanToday() ?? `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

/** 숫자를 언제 받아 왔는지 알리는 글. "조회 (날짜) 09:04 (KST)" */
export function loadedAtText(): string {
  const day = koreanToday();
  if (!day) return '';
  const time = formatInKorea('ko-KR', { hour: '2-digit', minute: '2-digit', hour12: false });
  return time === null ? `조회 ${day} (KST)` : `조회 ${day} ${time} (KST)`;
}

/** 이번 달에서 `monthsAgo` 달 앞의 첫날. */
function firstDay(base: string, monthsAgo: number): string {
  const date = new Date(Date.UTC(yearOf(base), monthOf(base) - 1 - monthsAgo, 1));
  return `${date.getUTCFullYear()}-${pad(date.getUTCMonth() + 1)}-01`;
}

/** 그 날이 든 달의 말일. */
function lastDay(day: string): string {
  return `${day.slice(0, 8)}${pad(lastDateOf(yearOf(day), monthOf(day)))}`;
}

function presetRange(preset: string): { from: string; to: string } {
  const base = today();
  if (preset === 'last_month') {
    const from = firstDay(base, 1);
    return { from, to: lastDay(from) };
  }
  if (preset === 'last_3_months') return { from: firstDay(base, 2), to: lastDay(base) };
  if (preset === 'this_year') return { from: `${base.slice(0, 4)}-01-01`, to: `${base.slice(0, 4)}-12-31` };
  return { from: firstDay(base, 0), to: lastDay(base) };
}

/** 두 날 사이의 날수. 양 끝을 모두 센다. */
export function daysBetween(from: string, to: string): number {
  const at = (day: string): number => Date.UTC(yearOf(day), monthOf(day) - 1, dateOf(day));
  return Math.round((at(to) - at(from)) / DAY_MS) + 1;
}

/**
 * 구간을 사람이 부르는 이름으로 적는다. 꼭 맞는 달이면 "10월" · "8~10월", 달 중간이면 "10월 3일~10월 16일".
 * 올해가 아니면 해를 붙인다. 그래야 올해와 작년 같은 달이 한 화면에서 갈린다.
 */
export function rangeName(from: string | null | undefined, to: string | null | undefined): string {
  if (!isDay(from) || !isDay(to)) return '';
  const wholeMonths = from.endsWith('-01') && to === lastDay(to);
  const year = (day: string): string => `${day.slice(2, 4)}년 `;
  const name = (day: string): string => (wholeMonths ? `${monthOf(day)}월` : dayName(day));
  if (yearOf(from) !== yearOf(to)) return `${year(from)}${name(from)}~${year(to)}${name(to)}`;
  const prefix = yearOf(from) === yearOf(today()) ? '' : year(from);
  if (!wholeMonths) return `${prefix}${name(from)}~${name(to)}`;
  return prefix + (monthOf(from) === monthOf(to) ? name(to) : `${monthOf(from)}~${name(to)}`);
}

/** "10월 3일" */
export function dayName(day: string): string {
  return `${monthOf(day)}월 ${dateOf(day)}일`;
}

/** 해까지 적은 구간. 뒤쪽 해는 앞과 다를 때만 붙인다. */
export function fullRangeName(from: string, to: string): string {
  const year = (day: string): string => `${day.slice(0, 4)}년 `;
  const end = from.slice(0, 4) === to.slice(0, 4) ? dayName(to) : year(to) + dayName(to);
  return `${year(from)}${dayName(from)} ~ ${end}`;
}

/** 화면을 처음 열 때의 기간. 이번 달을 날마다 보고, 앞 기간과 견준다. */
export function initialPeriod(): Period {
  return {
    ...presetRange(DEFAULT_PRESET), preset: DEFAULT_PRESET, granularity: 'day', compare: true, cumulative: false,
  };
}

/** 고를 수 없는 범위면 까닭을, 괜찮으면 빈 글자를 돌려준다. */
function rangeProblem(from: string, to: string): string {
  if (!isDay(from) || !isDay(to)) return '시작일과 종료일을 모두 고르세요.';
  if (from > to) return '시작일이 종료일보다 뒤입니다.';
  if (daysBetween(from, to) > MAX_RANGE_DAYS) return `기간은 최대 ${MAX_RANGE_DAYS}일까지 고를 수 있습니다.`;
  return '';
}

/** 범위에 맞는 단위. 직접 고른 범위는 막대가 너무 가늘어질 때만 단위를 키운다. */
function fittingGranularity(period: Period): Granularity {
  const fixed = PRESET_GRANULARITY[period.preset];
  if (fixed) return fixed;
  const days = daysBetween(period.from, period.to);
  if (days > 120) return 'month';
  return days > 62 && period.granularity === 'day' ? 'week' : period.granularity;
}

function press(buttons: readonly HTMLElement[], attribute: string, value: string): void {
  for (const button of buttons) button.setAttribute('aria-pressed', String(button.getAttribute(attribute) === value));
}

function syncToggle(button: HTMLButtonElement | null, pressed: boolean, disabled: boolean): void {
  if (!button) return;
  button.disabled = disabled;
  button.setAttribute('aria-pressed', String(pressed));
}

/** 고른 기간을 다른 탭에 알린다. 같은 값을 다시 적으면 다른 탭이 같은 조회를 또 하므로 바뀔 때만 적는다. */
function publishRange(root: HTMLElement, period: Period): void {
  const value = `${period.from}..${period.to}`;
  if (root.getAttribute('data-settlement-date-range') !== value) root.setAttribute('data-settlement-date-range', value);
}

/** 단추와 날짜 칸을 지금 기간에 맞춘다. 누적은 날마다 볼 때만 켤 수 있다. */
function syncBar(root: HTMLElement, period: Period): void {
  const daily = period.granularity === 'day';
  if (!daily) period.cumulative = false;
  press(findAll(root, '[data-settlement-granularity]'), 'data-settlement-granularity', period.granularity);
  press(findAll(root, '[data-settlement-preset]'), 'data-settlement-preset', period.preset);
  syncToggle(find<HTMLButtonElement>(root, '[data-settlement-cumulative]'), period.cumulative, !daily);
  syncToggle(find<HTMLButtonElement>(root, '[data-settlement-compare]'), period.compare, false);
  const from = find<HTMLInputElement>(root, '[data-settlement-date-from]');
  const to = find<HTMLInputElement>(root, '[data-settlement-date-to]');
  if (from) from.value = period.from;
  if (to) to.value = period.to;
  publishRange(root, period);
}

/** 기간을 바꾼다. 고를 수 없는 범위면 까닭만 보이고 false 를 돌려준다. */
function changeRange(root: HTMLElement, period: Period, from: string, to: string, preset: string): boolean {
  const problem = rangeProblem(from, to);
  const note = find(root, '[data-settlement-range-error]');
  if (note) {
    note.textContent = problem;
    note.hidden = !problem;
  }
  if (problem) return false;
  Object.assign(period, { from, to, preset });
  period.granularity = fittingGranularity(period);
  syncBar(root, period);
  return true;
}

function isGranularity(value: string | null): value is Granularity {
  return value === 'day' || value === 'week' || value === 'month';
}

/** 누른 단추에 맞춰 기간을 바꾸고, 다시 받아 올지 다시 그리기만 할지 알린다. */
function onClick(root: HTMLElement, period: Period, handlers: PeriodHandlers, event: Event): void {
  const preset = closestTo(event, '[data-settlement-preset]')?.getAttribute('data-settlement-preset');
  if (preset) {
    const { from, to } = presetRange(preset);
    if (changeRange(root, period, from, to, preset)) handlers.onReload();
    return;
  }
  const granularity = closestTo(event, '[data-settlement-granularity]')
    ?.getAttribute('data-settlement-granularity') ?? null;
  if (isGranularity(granularity)) {
    if (granularity === period.granularity) return;
    period.granularity = granularity;
    syncBar(root, period);
    handlers.onReload();
    return;
  }
  if (closestTo(event, '[data-settlement-compare]')) period.compare = !period.compare;
  else if (closestTo(event, '[data-settlement-cumulative]')) period.cumulative = !period.cumulative;
  else return;
  syncBar(root, period);
  handlers.onRedraw();
}

/** 기간 바를 잇는다. `period` 는 누를 때마다 제자리에서 바뀐다. */
export function setUpPeriod(root: HTMLElement, period: Period, handlers: PeriodHandlers): void {
  root.addEventListener('click', (event) => onClick(root, period, handlers, event));
  // 해를 치는 도중의 값으로 조회하지 않게, 입력을 마쳤을 때만 받아들인다.
  root.addEventListener('change', (event) => {
    if (!(event.target instanceof Element) || !event.target.matches(DATE_FIELDS)) return;
    const from = find<HTMLInputElement>(root, '[data-settlement-date-from]')?.value ?? '';
    const to = find<HTMLInputElement>(root, '[data-settlement-date-to]')?.value ?? '';
    if (changeRange(root, period, from, to, '')) handlers.onReload();
  });
  syncBar(root, period);
}
