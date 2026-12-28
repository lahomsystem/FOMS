/** 통계 화면의 숫자와 기간을 글로 바꾼다. */
import { T } from '../lib/words';
import type { Period } from './types';

/** 천 단위 쉼표를 찍고 소수는 한 자리까지 보인다. */
export function num(n: number): string {
  return Number(n || 0).toLocaleString('ko-KR', { maximumFractionDigits: 1 });
}

export function one(n: number | undefined): string {
  return Number(n || 0).toFixed(1);
}

export function pct(n: number): string {
  const sign = n > 0 ? '+' : n < 0 ? '\u2212' : '';
  return sign + Math.abs(n) + '%';
}

export function periodName(period: Period): string {
  return period.kind === 'month' ? T('{n}월', { n: period.month }) : period.label;
}

export function compareWord(kind: string): string {
  if (kind === 'month') return T('지난달보다');
  if (kind === 'week') return T('지난주보다');
  return T('지난 기간보다');
}
