/** 날짜 단추 줄과 날짜별 묶음. */
import { dayTitle, nearWord, parseDay, shiftIso, weekdayOf } from '../../shell/dates';
import { html, type Html } from '../../shell/html';
import { doneDay } from './orders';
import type { Row } from './types';

/** 오늘까지 며칠을 단추로 둘까. 월요일에도 지난주 날이 보이도록 7일을 둔다. */
const NEAR_DAYS = 7;

/** 이미 늦은 날부터 놓인 줄을 날짜마다 제목 줄과 상자로 묶는다. */
export function dayGroupsHtml(rows: readonly Row[], today: string, rowHtml: (row: Row) => Html, boxClass: string): Html {
  const groups: { day: string; rows: Row[] }[] = [];
  for (const row of rows) {
    const day = doneDay(row);
    const last = groups[groups.length - 1];
    if (last?.day === day) last.rows.push(row);
    else groups.push({ day, rows: [row] });
  }
  return html`${groups.map((group) => html`
    <div class="foms-cmp-day-head"><b>${dayTitle(group.day, today)}</b><span>${group.rows.length}건</span></div>
    <div class="${boxClass}">${group.rows.map(rowHtml)}</div>`)}`;
}

interface DayNav {
  today: string;
  selected: string;
  countOn: (day: string) => number;
  /** 단추를 누를 때 읽을 data 속성 이름. 폰과 PC 가 다르다. */
  attr: 'data-cmp-day' | 'data-cmp-desk-day';
  wide?: boolean;
}

function dayButton({ attr, selected }: DayNav, key: string, label: string, sub: string): Html {
  const active = key === selected;
  return html`<button type="button" class="foms-cmp-day${active ? ' is-active' : ''}" ${attr}="${key}"
    aria-pressed="${String(active)}"><b>${label}</b> <span>${sub}</span></button>`;
}

/** 달력에서 고른 먼 날은 며칠인지 헷갈리지 않게 월까지 적는다. */
function oneDayButton(nav: DayNav, iso: string, isNear: boolean): Html {
  const count = `${nav.countOn(iso)}건`;
  const near = nearWord(iso, nav.today);
  if (near) return dayButton(nav, iso, near, count);
  const day = parseDay(iso);
  const weekday = day ? weekdayOf(day) : '';
  const label = isNear && day ? String(day.getDate()) : iso.slice(5, 10);
  if (!nav.wide) return dayButton(nav, iso, label, `${weekday} ${count}`);
  return dayButton(nav, iso, `${label}${isNear ? '일' : ''} ${weekday}`, count);
}

function calendarButton({ attr, today, wide }: DayNav): Html {
  const size = wide ? 16 : 20;
  return html`<span class="foms-cmp-day is-cal${wide ? ' is-wide' : ''}">
    <svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"
      stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <rect x="3.5" y="5" width="17" height="15" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>
    </svg>${wide ? '다른 날 고르기' : ''}
    <input type="date" ${attr}-pick max="${today}" aria-label="달력에서 날짜 고르기">
  </span>`;
}

/** 전체 · 오늘 · 어제 · 지난 7일 · 달력에서 고른 날. */
export function dayNavHtml(nav: DayNav): Html {
  const nearDays = parseDay(nav.today) ? Array.from({ length: NEAR_DAYS }, (_, i) => shiftIso(nav.today, -i)) : [];
  const isFar = nav.selected !== 'all' && !nearDays.includes(nav.selected);
  return html`<nav class="foms-cmp-days${nav.wide ? ' is-wide' : ''}" aria-label="날짜 고르기">
    ${nav.wide ? html`<span class="foms-cmp-days__label">날짜</span>` : ''}
    ${dayButton(nav, 'all', '전체', '이번 주')}
    ${nearDays.map((iso) => oneDayButton(nav, iso, true))}
    ${isFar ? oneDayButton(nav, nav.selected, false) : ''}
    ${calendarButton(nav)}
  </nav>`;
}
