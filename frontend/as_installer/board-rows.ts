/** AS 기사 목록의 줄과 묶음 그리기. */
import { weekdayOf } from '../shell/dates';
import { html, NOTHING } from '../shell/html';
import type { Html } from '../shell/html';
import { isLate } from './board-state';
import type { AsRow } from './board-state';

/** 날짜별 목록은 줄 앞에 시간을, 지역별 목록은 날짜를 적는다. */
export type ListMode = 'date' | 'region';

/** "12/14". */
function monthDay(iso: string): string {
  return `${iso.slice(5, 7)}/${iso.slice(8, 10)}`;
}

/** "12월 14일 (월)". 예전에 적은 방문일에는 "2025-4-1" 처럼 0 이 빠진 것도 있어 숫자로 나눠 읽는다. */
function dayHead(iso: string): string {
  const [year = NaN, month = NaN, date = NaN] = iso.split('-').map(Number);
  const day = new Date(year, month - 1, date);
  return Number.isNaN(day.getTime()) ? '' : `${day.getMonth() + 1}월 ${day.getDate()}일 (${weekdayOf(day)})`;
}

function whenHtml(row: AsRow, today: string, mode: ListMode): Html {
  if (!row.visit_date) return html`<span class="mt nd">${(mode === 'date' && row.visit_time) || '미정'}</span>`;
  if (mode === 'date') return html`<span class="mt">${row.visit_time || '-'}</span>`;
  if (row.visit_date === today) return html`<span class="mt">오늘</span>`;
  return html`<span class="mt${isLate(row, today) ? ' late' : ''}">${monthDay(row.visit_date)}</span>`;
}

function workerHtml(row: AsRow): Html {
  if (row.is_mine) return html`<span class="mw me">나</span>`;
  return row.worker_name ? html`<span class="mw">${row.worker_name}</span>` : html`<span class="mw none">기사 미정</span>`;
}

function rowHtml(row: AsRow, today: string, mode: ListMode): Html {
  const round = Number(row.round) || 1;
  const place = [row.region, row.dong].filter(Boolean).join(' ');
  return html`<button type="button" class="asi-mrow" data-asi-open="${row.order_id}">
    ${whenHtml(row, today, mode)}
    <div class="mb">
      <div class="m1">${row.customer_name || '이름 없음'}${round >= 2 ? html`<i>${round}회차</i>` : NOTHING}</div>
      <div class="m2">${[place, row.summary].filter(Boolean).join(' · ')}</div>
    </div>
    ${workerHtml(row)}
  </button>`;
}

/** 머리 한 줄과 그 아래 줄들. 줄이 없으면 머리도 그리지 않는다. */
export function groupHtml(title: Html | string, rows: readonly AsRow[], today: string, mode: ListMode, isToday = false): Html {
  if (!rows.length) return NOTHING;
  return html`<div class="asi-mday${isToday ? ' today' : ''}"><div>${title}</div><span>${rows.length}건</span></div>
    <div class="asi-mlist">${rows.map((row) => rowHtml(row, today, mode))}</div>`;
}

/** 하루치 묶음. 오늘이면 '오늘', 지났는데 못 끝낸 것이 있으면 '지남' 을 붙인다. */
export function dayGroupHtml(iso: string, rows: readonly AsRow[], today: string): Html {
  const isToday = iso === today;
  const late = iso < today && rows.some((row) => !row.completed_date);
  const mark = late ? html` · <i class="late">지남</i>` : NOTHING;
  return groupHtml(html`${dayHead(iso)}${isToday ? ' · 오늘' : mark}`, rows, today, 'date', isToday);
}
