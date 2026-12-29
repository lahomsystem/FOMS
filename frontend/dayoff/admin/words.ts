/** 휴무 신청 한 건을 화면 글로 바꾼다. 휴대폰 목록 · 컴퓨터 창 · 설정 칸이 함께 쓴다. */
import type { Html } from '../../shell/html';
import { html } from '../../shell/html';
import { monthDay, weekdayName, yearMonth } from '../days';
import type { DayoffRequest, MonthDays } from './data';

/** 한 달에 이만큼 쉬면 붉게 알린다. */
const MANY_DAYS = 4;

const CANCELED = { look: 'fdo-b-cancel', text: '기사님이 취소' };
const REMOVED = { look: 'fdo-b-cancel', text: '출고에서 취소' };
const BADGES = new Map([
  ['WAITING', { look: 'fdo-b-wait', text: '기다림' }],
  ['APPROVED', { look: 'fdo-b-ok', text: '받음' }],
  ['REJECTED', { look: 'fdo-b-no', text: '안 됨' }],
]);

export function badge(request: DayoffRequest): Html {
  const { look, text } = request.canceled_by_shipment ? REMOVED : BADGES.get(request.status) ?? CANCELED;
  return html`<span class="fdo-badge ${look}">${text}</span>`;
}

const dayOnly = (iso: string): string => `${Number(iso.slice(8, 10))}일`;

/** 이른 날부터 적는다. 앞 날짜와 같은 달이면 달을 빼고 적는다. */
function shortDays(request: DayoffRequest): { iso: string; text: string }[] {
  const days = [...request.dates ?? []].sort();
  return days.map((iso, i) => {
    const before = days[i - 1];
    const sameMonth = before !== undefined && yearMonth(before) === yearMonth(iso);
    return { iso, text: sameMonth ? dayOnly(iso) : monthDay(iso) };
  });
}

/** "12월 28일(월) · 29일(화)". 날짜 하나가 두 줄로 갈리지 않게 저마다 묶는다. */
export function datesWithWeekday(request: DayoffRequest): Html[] {
  return shortDays(request).map(({ iso, text }, i) => (
    html`${i ? ' · ' : ''}<span class="fdo-dt">${text}(${weekdayName(iso)})</span>`));
}

/** "12월 28일, 29일" */
export function plainDates(request: DayoffRequest): string {
  return shortDays(request).map(({ text }) => text).join(', ');
}

export interface DaysOff {
  approved: number;
  /** 이번 신청 말고 아직 안 받은 신청. */
  otherWaiting: number;
  asked: number;
  total: number;
}

/** 신청이 여러 달에 걸치면 가장 많이 쉬는 달을 센다. */
export function daysOff(request: DayoffRequest): DaysOff {
  const [first, ...rest] = request.month_breakdown ?? [];
  if (!first) return { approved: 0, otherWaiting: 0, asked: (request.dates ?? []).length, total: Number(request.month_count) || 0 };
  const most = rest.reduce<MonthDays>((top, month) => (month.total > top.total ? month : top), first);
  return {
    approved: most.approved,
    otherWaiting: Math.max(0, most.total - most.approved - most.this_request),
    asked: most.this_request,
    total: most.total,
  };
}

const alertWhenMany = (days: DaysOff, text: string): Html => (
  days.total >= MANY_DAYS ? html`<b class="fdo-over">${text}</b>` : html`${text}`);

export function totalDays(days: DaysOff): Html {
  return alertWhenMany(days, `${days.total}번`);
}

export function longSum(days: DaysOff): Html {
  const waiting = days.otherWaiting ? `아직 안 받은 신청 ${days.otherWaiting}번 + ` : '';
  return html`이번 달 휴무: 받은 휴무 ${days.approved}번 + ${waiting}이번 신청 ${days.asked}번 = ${totalDays(days)}`;
}

export function shortSum(days: DaysOff): Html {
  const waiting = days.otherWaiting ? `안 받은 신청 ${days.otherWaiting}번 + ` : '';
  return alertWhenMany(days, `받은 휴무 ${days.approved}번 + ${waiting}이번 ${days.asked}번 = ${days.total}번`);
}

/** "12-24" */
function askedDay(request: DayoffRequest): string {
  return (request.created_at ?? '').slice(5, 10);
}

/** 신청한 날 · 취소한 날과 기사님이 적은 말. */
export function askedLine(request: DayoffRequest): string {
  const canceled = request.status === 'CANCELED' && request.decided_at ? ` · ${request.decided_at.slice(5, 10)} 취소` : '';
  const asked = `${askedDay(request)} 신청${canceled}`;
  return request.memo ? `${asked} · ${request.memo}` : asked;
}

export function clashLines(request: DayoffRequest): Html[] {
  return (request.clashes ?? []).map(({ date, count }) => (
    html`<div class="fdo-clash">${monthDay(date)}(${weekdayName(date)})에 이미 시공 ${count}곳이 잡혀 있습니다</div>`));
}

/** "28일 3곳, 29일 1곳" */
export function shortClashes(request: DayoffRequest): string {
  return (request.clashes ?? []).map(({ date, count }) => `${dayOnly(date)} ${count}곳`).join(', ');
}

/** "28일 시공 3곳 잡혀 있음, 29일 시공 1곳 잡혀 있음" */
export function fullClashes(request: DayoffRequest): string {
  return (request.clashes ?? []).map(({ date, count }) => `${dayOnly(date)} 시공 ${count}곳 잡혀 있음`).join(', ');
}
