/** 날짜 글자(YYYY-MM-DD) 셈과 표시 글. */

const WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'];

function twoDigits(n: number): string {
  return `0${n}`.slice(-2);
}

/** 날짜가 아니면 null. */
export function parseDay(iso: string): Date | null {
  const day = new Date(`${iso}T00:00:00`);
  return Number.isNaN(day.getTime()) ? null : day;
}

export function weekdayOf(day: Date): string {
  return WEEKDAYS[day.getDay()] ?? '';
}

export function shiftIso(iso: string, days: number): string {
  const day = new Date(`${iso}T00:00:00`);
  day.setDate(day.getDate() + days);
  return `${day.getFullYear()}-${twoDigits(day.getMonth() + 1)}-${twoDigits(day.getDate())}`;
}

/** '오늘' · '어제', 그 밖의 날은 빈 글자. */
export function nearWord(iso: string, today: string): string {
  if (iso === today) return '오늘';
  return iso === shiftIso(today, -1) ? '어제' : '';
}

/** "12월 14일(일) · 오늘" · "12월 12일(금)". */
export function dayTitle(iso: string, today: string): string {
  const day = parseDay(iso);
  if (!day) return '날짜 없음';
  const title = `${day.getMonth() + 1}월 ${day.getDate()}일(${weekdayOf(day)})`;
  const near = nearWord(iso, today);
  return near ? `${title} · ${near}` : title;
}

/** "오늘" · "어제" · "12-12". */
export function dayWord(iso: string, today: string): string {
  if (!iso) return '-';
  return nearWord(iso, today) || iso.slice(5, 10);
}

/** "12-12(금)". 날짜가 아니면 받은 글 그대로. */
export function dayWithWeekday(iso: string): string {
  const day = parseDay(iso.slice(0, 10));
  return day ? `${iso.slice(5, 10)}(${weekdayOf(day)})` : iso;
}

/** iso 가 고른 날에 드는가. 'all' 은 이번 주(월~일), 빈 값은 언제든. */
export function isInDay(iso: string | null | undefined, day: string, today: string): boolean {
  if (!day) return true;
  if (!iso) return false;
  if (day !== 'all') return iso === day;
  const monday = shiftIso(today, -((new Date(`${today}T00:00:00`).getDay() + 6) % 7));
  return iso >= monday && iso <= shiftIso(monday, 6);
}
