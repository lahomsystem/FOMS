/** 휴무 달력에서 쓰는 날짜 글자와 달 번호. */
import { parseDay, weekdayOf } from '../../shell/dates';

export const WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'];

const twoDigits = (n: number): string => String(n).padStart(2, '0');

export function isoOf(year: number, month: number, day: number): string {
  return `${year}-${twoDigits(month)}-${twoDigits(day)}`;
}

/** 휴대폰의 오늘 날짜. 서버가 오늘을 알려 주지 않았을 때만 쓴다. */
export function phoneToday(): string {
  const now = new Date();
  return isoOf(now.getFullYear(), now.getMonth() + 1, now.getDate());
}

/** 날짜 글(연-월-일)을 "몇 월 며칠"로 바꾼다. 앞의 0 은 뺀다. */
export function monthDay(iso: string): string {
  return `${Number(iso.slice(5, 7))}월 ${Number(iso.slice(8, 10))}일`;
}

export function weekdayName(iso: string): string {
  const day = parseDay(iso);
  return day ? weekdayOf(day) : '';
}

export function yearMonth(iso: string): string {
  return iso.slice(0, 7);
}

/** 해와 달을 이어지는 번호 하나로 바꾼다. 해가 바뀌어도 앞뒤 달은 1 차이다. */
export function monthNumber(iso: string): number {
  return Number(iso.slice(0, 4)) * 12 + Number(iso.slice(5, 7)) - 1;
}

export function monthOf(number: number): { year: number; month: number } {
  return { year: Math.floor(number / 12), month: (number % 12) + 1 };
}
