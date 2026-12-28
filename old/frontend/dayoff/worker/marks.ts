/** 서랍의 "대기 n" 과 첫 화면 주 달력의 "휴무" 표시. */
import type { DayoffInfo } from './data';

function markWaiting(count: number): void {
  document.querySelectorAll<HTMLElement>('[data-foms-dayoff-wait]').forEach((badge) => {
    badge.textContent = `대기 ${count}`;
    badge.hidden = !count;
  });
}

function markDay(day: HTMLElement, isOff: boolean): void {
  const tag = day.querySelector('.fld-week__offtag');
  day.classList.toggle('fld-week__day--off', isOff);
  if (!isOff) tag?.remove();
  if (!isOff || tag) return;
  const added = document.createElement('span');
  added.className = 'fld-week__offtag';
  added.textContent = '휴무';
  day.appendChild(added);
}

export function paintMarks(info: DayoffInfo | null): void {
  markWaiting((info?.requests ?? []).filter((request) => request.status === 'WAITING').length);
  const offDates = info?.off_dates ?? [];
  document.querySelectorAll<HTMLElement>('.fld-week__day[data-date]').forEach((day) => {
    markDay(day, offDates.includes(day.dataset.date ?? ''));
  });
}
