/** 휴무 신청 창의 달력과 합계 줄. */
import type { Html } from '../../shell/html';
import { html, NOTHING } from '../../shell/html';
import type { DayoffInfo } from './data';
import { monthCount, requestOn, waitingDates } from './data';
import { isoOf, monthDay, monthOf, WEEKDAYS, yearMonth } from '../days';

/** 한 달에 이만큼 쉬면 물량 배정에 불리할 수 있다고 알린다. */
export const MANY_DAYS = 4;

interface Look {
  /** 칸의 class. 평범한 날은 비어 있다. */
  name: string;
  tag: string;
}

/** 앞에 있을수록 먼저다. 받은 휴무와 기다리는 신청은 신청할 수 없는 날이 되어도 그대로 보인다. */
function lookOf(day: string, info: DayoffInfo, waiting: string[], picks: readonly string[]): Look {
  if (info.off_dates?.includes(day)) return { name: 'is-done', tag: '휴무' };
  if (waiting.includes(day)) return { name: 'is-wait', tag: '기다림' };
  if (day < (info.min_date || info.today || '')) return { name: 'is-lock', tag: '' };
  if (picks.includes(day)) return { name: 'is-pick', tag: '고름' };
  if (info.work_dates?.includes(day)) return { name: 'is-work', tag: '시공' };
  return { name: '', tag: '' };
}

function dayCell(day: string, { name, tag }: Look): Html {
  const locked = name === 'is-lock' ? html` aria-disabled="true"` : NOTHING;
  const label = tag ? `${monthDay(day)} ${tag}` : monthDay(day);
  return html`<button type="button" class="fdo-c ${name}" data-fdo-d="${day}"${locked} aria-label="${label}">${
    Number(day.slice(8))}${tag ? html`<small>${tag}</small>` : NOTHING}</button>`;
}

export function calendarCells(month: number, info: DayoffInfo, picks: readonly string[]): Html {
  const { year, month: monthInYear } = monthOf(month);
  const blanks = new Date(year, monthInYear - 1, 1).getDay();
  const days = new Date(year, monthInYear, 0).getDate();
  const waiting = waitingDates(info);
  const cells = Array.from({ length: days }, (_, i) => {
    const day = isoOf(year, monthInYear, i + 1);
    return dayCell(day, lookOf(day, info, waiting, picks));
  });
  return html`${WEEKDAYS.map((name) => html`<div class="fdo-w">${name}</div>`)}${
    Array.from({ length: blanks }, () => html`<div class="fdo-c is-blank" aria-hidden="true"></div>`)}${cells}`;
}

export interface MonthSum {
  approved: number;
  waiting: number;
  picked: number;
  total: number;
}

export function sumOf(month: number, info: DayoffInfo, picks: readonly string[]): MonthSum {
  const { year, month: monthInYear } = monthOf(month);
  const shown = yearMonth(isoOf(year, monthInYear, 1));
  const { approved, waiting } = monthCount(info, shown);
  const picked = picks.filter((day) => yearMonth(day) === shown).length;
  return { approved, waiting, picked, total: approved + waiting + picked };
}

/** 좁은 휴대폰에서 "이번 신청 2번" 같은 말이 두 줄로 갈리지 않게, 줄은 + 와 = 옆에서만 바뀐다. */
export function sumLine(picks: readonly string[], sum: MonthSum, info: DayoffInfo): Html {
  if (!picks.length) {
    const taken = [...info.off_dates ?? [], ...waitingDates(info)].some((date) => requestOn(date, info));
    return html`쉴 날을 눌러 고르세요. 여러 날 골라도 됩니다.${taken ? html`<br>신청한 날을 누르면 취소할 수 있습니다.` : NOTHING}`;
  }
  const approved = `이번 달 휴무: 받은 휴무 ${sum.approved}번`.replace(/ /g, '\u00a0');
  const waiting = `아직 안 받은 신청 ${sum.waiting}번`.replace(/ /g, '\u00a0');
  const picked = `이번 신청 ${sum.picked}번`.replace(/ /g, '\u00a0');
  return html`고른 날 <b>${picks.map(monthDay).join(', ')}</b><br>${approved} + ${waiting} + ${picked} = <b>${sum.total}번</b>`;
}
