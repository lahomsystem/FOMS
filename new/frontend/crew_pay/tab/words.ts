/** 숫자와 날짜를 화면에 보일 글로 바꾸고, 칸에 적힌 글을 숫자로 읽는다. 돈은 서버가 준 값을 그대로 보일 뿐 여기서 세지 않는다. */

import type { Day, Person, TaxType } from './types';

/** 서버의 숫자 칸. 소수는 글로 오기도 하고, 모르는 값은 비어 온다. */
export type Amount = number | string | null | undefined;

export const TAX_LABELS: Readonly<Record<TaxType, string>> = {
  WITHHOLD_3_3: '3.3% 공제 지급', VAT_10: '세금계산서', NONE: '세금 없이 지급', UNSET: '지급 방식 정하지 않음',
};
export const TAX_CHIPS: Readonly<Record<TaxType, string>> = {
  WITHHOLD_3_3: '3.3%', VAT_10: '세금계산서', NONE: '세금 없음', UNSET: '방식 없음',
};
export const TAX_NOTES: Readonly<Partial<Record<TaxType, string>>> = {
  WITHHOLD_3_3: '합계에서 3.3%를 뺀 금액을 지급합니다. 소득세 3%와 지방소득세 0.3%를 따로 10원 단위로 내려서 더합니다.',
  VAT_10: '시공비 · 5자 채움 · 운임 · 추가를 모두 합친 금액에 부가세 10%를 더해 세금계산서로 받습니다.',
};

const NO_VALUE = '—';
const WEEKDAYS = '일월화수목금토';
/** 서버가 하루 최소 자수를 주지 않았을 때 쓰는 값. */
const DAY_MIN_UNITS = 5;
const KOREA_AHEAD_MS = 9 * 3600 * 1000;

const twoDigits = (value: number): string => String(value).padStart(2, '0');

export function won(value: Amount): string {
  if (value === null || value === undefined || value === '') return NO_VALUE;
  const amount = Number(value);
  return isFinite(amount) ? Math.round(amount).toLocaleString('ko-KR') : NO_VALUE;
}

/** 더하고 빼는 표시를 앞에 붙인 금액. */
export function signed(value: Amount): string {
  const amount = Number(value) || 0;
  const sign = amount > 0 ? '+' : amount < 0 ? '−' : '';
  return sign + won(Math.abs(amount));
}

/** 가불을 뺀 실지급액. 가불 칸이 없는 옛 자료는 받을 돈을 그대로 쓴다. */
export function netPay(person: Pick<Person, 'pay' | 'pay_after_advance'> | null | undefined): Amount {
  if (!person) return null;
  return person.pay_after_advance ?? person.pay;
}

/** 자수를 소수 첫째 자리까지 보인다. */
export function units(value: Amount): string {
  const amount = Number(value);
  return isFinite(amount) ? amount.toFixed(1) : NO_VALUE;
}

/** 자수를 둘째 자리까지 보인다. 끝이 0 이면 첫째 자리까지만 쓴다. */
export function unitsExact(value: Amount): string {
  const amount = Number(value);
  if (value === null || value === undefined || value === '' || !isFinite(amount)) return NO_VALUE;
  const text = amount.toFixed(2);
  return text.endsWith('0') ? text.slice(0, -1) : text;
}

/** 그날 하루의 최소 자수. */
export function dayMinimum(day: Pick<Day, 'min_units'> | null | undefined): number {
  const minimum = Number(day?.min_units);
  return minimum > 0 ? minimum : DAY_MIN_UNITS;
}

/** "5자", "4.5자". */
export function dayMinText(day: Pick<Day, 'min_units'> | null | undefined): string {
  return `${Math.round(dayMinimum(day) * 10) / 10}자`;
}

/** 해를 떼고 달과 날만 빗금으로 잇는다. */
export function shortDay(day: string | null | undefined): string {
  const found = /^\d{4}-(\d{2})-(\d{2})/.exec(day || '');
  return found ? `${found[1]}/${found[2]}` : day || '';
}

export function weekday(day: string | null | undefined): string {
  const date = new Date(`${day || ''}T00:00:00`);
  return isNaN(date.getTime()) ? '' : WEEKDAYS.charAt(date.getDay());
}

/** 해를 떼고 "3월"처럼 쓴다. */
export function monthLabel(month: string | null | undefined): string {
  const found = /^\d{4}-(\d{2})/.exec(month || '');
  return found ? `${Number(found[1])}월` : month || '';
}

/** 서버 시각을 한국의 달과 날로 바꾼다. 시간대가 안 적힌 시각은 세계 표준시다. */
export function koreanDay(time: string | null | undefined): string {
  if (!time) return '';
  const date = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(time) ? time : `${time}Z`);
  if (isNaN(date.getTime())) return '';
  const korean = new Date(date.getTime() + KOREA_AHEAD_MS);
  return `${twoDigits(korean.getUTCMonth() + 1)}/${twoDigits(korean.getUTCDate())}`;
}

export function isMonth(month: string | null | undefined): boolean {
  return /^\d{4}-(0[1-9]|1[0-2])$/.test(month || '');
}

/** 처음 보여 줄 달은 지난달이다. */
export function lastMonth(): string {
  const date = new Date();
  date.setDate(1);
  date.setMonth(date.getMonth() - 1);
  return `${date.getFullYear()}-${twoDigits(date.getMonth() + 1)}`;
}

export function daysInMonth(month: string): number {
  return new Date(Number(month.slice(0, 4)), Number(month.slice(5, 7)), 0).getDate();
}

/** 금액 칸의 글을 정수로 읽는다. 빈칸은 null, 숫자가 아니면 NaN 이다. */
export function readWon(text: string): number | null {
  const digits = text.replace(/[\s,원]/g, '');
  if (!digits) return null;
  return /^\d+$/.test(digits) ? parseInt(digits, 10) : NaN;
}

/** 소수 칸의 글을 서버에 보낼 글로 다듬는다. 빈칸은 null, 숫자가 아니면 NaN 이다. */
export function readDecimal(text: string): string | number | null {
  const digits = text.replace(/[\s,]/g, '');
  if (!digits) return null;
  return /^\d+(\.\d+)?$/.test(digits) ? digits : NaN;
}

/** 하루에 간 현장을 한 줄로 잇는다. */
export function sitesText(sites: Day['sites']): string {
  return (sites ?? []).map((site) => {
    if (!site || typeof site !== 'object') return String(site);
    return String(site.address || site.name || site.label || site.order_id || '');
  }).filter(Boolean).join(' · ');
}
