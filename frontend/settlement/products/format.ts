/** 제품별 탭의 숫자 · 글 표기. */

import { formatMan, formatTick } from '../lib/money';
import { make } from '../lib/dom';

/** 문장 조각. 그냥 글자이거나, 굵게 적을 글자이거나, 모양을 따로 주는 글자다. */
export type RichPart = string | { b: string } | { strong: string } | { cls: string; t: string };

/** 숫자로 읽히지 않는 값은 0 으로 친다. 글자로 온 숫자는 숫자로 읽는다. */
export function num(value: unknown): number {
  const number = Number(value);
  return Number.isFinite(number) ? number : 0;
}

/** 원을 "4,411만" 으로 적는다. */
export function won(value: unknown): string {
  return formatMan(num(value) / 10000);
}

export function wonUnit(value: unknown): string {
  return `${won(value)}원`;
}

/** 차트 세로 눈금. */
export function tick(value: number): string {
  const man = value / 10000;
  if (man === 0) return '0';
  return man >= 10000 ? formatTick(man) : `${Math.round(man).toLocaleString('ko-KR')}만`;
}

export function count(value: unknown): string {
  return Math.round(num(value)).toLocaleString('ko-KR');
}

export function pct(part: number, whole: number): number {
  return whole > 0 ? (part / whole) * 100 : 0;
}

export function pctText(part: number, whole: number, digits = 1): string {
  return whole > 0 ? `${pct(part, whole).toFixed(digits)}%` : '-';
}

/** "2026-03" 을 "3월" 이나 "2026년 3월" 로 적는다. */
export function monthKo(month: string, withYear = false): string {
  return `${withYear ? `${month.slice(0, 4)}년 ` : ''}${Number(month.slice(5, 7))}월`;
}

/** 서울 기준 오늘(YYYY-MM-DD). */
export function kstToday(): string {
  return new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10);
}

function richNode(part: RichPart): Node | string {
  if (typeof part === 'string') return part;
  if ('b' in part) return make('b', '', part.b);
  if ('strong' in part) return make('strong', '', part.strong);
  return make('span', part.cls, part.t);
}

/** 굵은 글씨가 섞인 문장을 요소 안에 이어 붙이고 그 요소를 돌려준다. */
export function rich<T extends Element>(node: T, parts: readonly RichPart[]): T {
  node.append(...parts.filter((part) => part !== '').map(richNode));
  return node;
}
