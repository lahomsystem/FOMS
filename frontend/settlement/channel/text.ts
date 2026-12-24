/** 숫자와 날짜를 네이버 정산 탭의 글로 바꾼다. 음수의 빼기표를 지우지 않고, 모르는 값은 0 이 아니라 '—' 로 적는다. */

import { formatMan, formatTick, toMan } from '../lib/money';
import { isDay } from '../shell/period';
import type { Amount, Dashboard, DailyBucket } from './model';

export const UNKNOWN = '—';
const HOUR_MS = 3600000;
const DAY_MS = 86400000;

const KOREAN_DAY = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit',
});
const KOREAN_STAMP = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'Asia/Seoul', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false,
});

export function isNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

export function isNegative(value: Amount): boolean {
  return isNumber(value) && value < 0;
}

/** "₩1,234,000" · "-₩389,000" */
export function wonText(value: Amount): string {
  if (!isNumber(value)) return UNKNOWN;
  const won = Math.round(value);
  return `${won < 0 ? '-' : ''}₩${Math.abs(won).toLocaleString('ko-KR')}`;
}

/** 늘고 준 것을 말하는 자리에 쓴다. 양수에도 + 를 붙인다. */
export function signedWonText(value: Amount): string {
  return isNumber(value) && value > 0 ? `+${wonText(value)}` : wonText(value);
}

/** 막대 옆과 눈금에 적는 짧은 금액. "838만" · "-1.2억" */
export function tickText(won: Amount): string {
  const man = toMan(won);
  return `${man < 0 ? '-' : ''}${formatTick(Math.abs(man))}`;
}

/** 한 줄에 여러 값을 적는 띠에서 쓰는 금액. "₩2억 1,430만" */
export function shortWonText(won: Amount): string {
  if (!isNumber(won)) return UNKNOWN;
  const man = toMan(won);
  return `₩${man < 0 ? '-' : ''}${formatMan(Math.abs(man))}`;
}

/** 0 에서 1 사이의 비율을 "5.0%" 로 적는다. */
export function ratioText(ratio: number | null | undefined, digits = 1): string {
  return isNumber(ratio) ? `${(ratio * 100).toFixed(digits)}%` : UNKNOWN;
}

/** 견줄 앞 기간의 이름. "전기(07-01~07-31)" */
export function previousName(range: Dashboard['range']): string {
  const { from, to } = range.prev ?? {};
  return isDay(from) && isDay(to) ? `전기(${from.slice(5)}~${to.slice(5)})` : '전기';
}

/** 한국의 오늘. */
export function koreanToday(): string {
  return KOREAN_DAY.format(new Date());
}

export function addDays(day: string, days: number): string {
  return new Date(Date.parse(day) + days * DAY_MS).toISOString().slice(0, 10);
}

/** 막대 아래에 적는 날. "9/1" · "9/1주" · "8월" */
export function bucketName(key: string, granularity: string): string {
  if (/^\d{4}-\d{2}$/.test(key)) return `${Number(key.slice(5))}월`;
  if (!isDay(key)) return key;
  const day = `${Number(key.slice(5, 7))}/${Number(key.slice(8, 10))}`;
  return granularity === 'week' ? `${day}주` : day;
}

/** 막대 안의 정산이 끝났는지. 끝난 것과 안 끝난 것이 섞였으면 두 금액을 나눠 적는다. */
export function bucketState(row: DailyBucket): string {
  if (row.completed) return ' (정산 완료)';
  if (!row.settled_amount) return ' (정산 예정)';
  return ` (일부 완료 — 완료 ${wonText(row.settled_amount)} · 미입금 ${wonText(row.expected_amount)})`;
}

/** 서버가 적어 준 시각. 시간대가 적혀 있지 않으면 UTC 다. */
function readTime(stamp: string): number {
  return Date.parse(/[zZ]$|[+-]\d{2}:\d{2}$/.test(stamp) ? stamp : `${stamp.replace(' ', 'T')}Z`);
}

/** 서버 시각을 한국 시각으로 적는다. "09-02 04:23". 시각이 없으면 빈 글자다. */
export function stampText(stamp: string | null | undefined): string {
  const time = stamp ? readTime(stamp) : NaN;
  if (Number.isNaN(time)) return '';
  const parts = Object.fromEntries(KOREAN_STAMP.formatToParts(time).map((part) => [part.type, part.value]));
  return `${parts['month']}-${parts['day']} ${parts['hour']}:${parts['minute']}`;
}

/** 지금부터 얼마나 지났는지. "방금 전" · "5시간 전" · "3일 전" */
export function agoText(stamp: string | null | undefined): string {
  const time = stamp ? readTime(stamp) : NaN;
  if (Number.isNaN(time)) return '';
  const hours = Math.max(0, (Date.now() - time) / HOUR_MS);
  if (hours < 1) return '방금 전';
  return hours < 48 ? `${Math.floor(hours)}시간 전` : `${Math.floor(hours / 24)}일 전`;
}
