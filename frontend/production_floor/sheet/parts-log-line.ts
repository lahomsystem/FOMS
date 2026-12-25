/** 바뀐 기록 한 건을 한 줄 글로 짓는다. 사람 이름은 번역하지 않는다. */

import { words } from '../lib/links';
import type { LogItem } from '../lib/sheet-links';
import { T } from '../lib/words';
import { toward } from './parts-final-sound';

const KST_MS = 9 * 36e5;

/** 한 일마다 [한글 낱말, 영어 표에서 찾을 낱말]. */
const KINDS: Record<string, [korean: string, forEnglish: string]> = {
  take: ['시작', '시작함'], join: ['같이 작업', '같이 작업함'], basic: ['기본', '기본'], done: ['완료', '완료함'], check: ['완료', '완료함'],
  undo: ['완료 취소', '완료 취소함'], release: ['시작 취소', '시작 취소함'], remove: ['시작 취소', '시작 취소함'],
  step_on: ['완료', '완료함'], step_off: ['완료 취소', '완료 취소함'],
};

export const isEnglish = (): boolean => words()?.on?.() ?? false;

/** 한국 시각을 UTC 칸에 담은 날짜. 읽을 때는 `getUTC…` 로 읽는다. */
export function koreanTime(iso?: string | null): Date | null {
  const time = Date.parse(iso || '');
  return Number.isNaN(time) ? null : new Date(time + KST_MS);
}

const twoDigits = (value: number): string => String(value).padStart(2, '0');
const monthDay = (date: Date): string => `${date.getUTCMonth() + 1}/${date.getUTCDate()}`;

/** 앞 기록과 같은 날이면 시각만 적는다. */
function whenText(date: Date | null, before: Date | null): string {
  if (!date) return '';
  const time = `${twoDigits(date.getUTCHours())}:${twoDigits(date.getUTCMinutes())}`;
  return before && monthDay(before) === monthDay(date) ? ` ${time}` : ` ${monthDay(date)} ${time}`;
}

/** 담당이 바뀐 기록. 반장이 남에게 넘겼으면 반장 이름과 앞 담당을 앞에 적는다. */
function takeoverText({ to_name: toName, from_name: from }: LogItem, by: string): string {
  const to = toName || by;
  const giver = by && to !== by ? `${by}: ${from ? `${from} → ` : ''}` : '';
  if (!to) return T('바뀜');
  return giver + (isEnglish() ? T('{name}에게 바뀜', { name: to }) : `${toward(to)} 바뀜`);
}

function removedText(target: string, by: string): string {
  const text = isEnglish() ? T('{name} 시작 취소했어요', { name: target }) : `${target} 시작 취소`;
  return by ? `${text} (${by})` : text;
}

function wordOf({ kind, word }: LogItem): string {
  const [korean, forEnglish] = KINDS[kind] ?? [kind, kind];
  if (!isEnglish()) return word || korean;
  // 영어 표에서 '취소'로 끝나는 글은 단추 글이라 한 일을 적은 글로 찾는다.
  return T(word ? word.replace(/ 취소$/, ' 취소했어요') : forEnglish);
}

function eventText(item: LogItem, by: string): string {
  const { kind, via, target_name: target, holder_name: holder } = item;
  if (kind === 'takeover') return takeoverText(item, by);
  if (via === 'part_marks' && kind === 'step_on') return T('도면 모두 완료');
  if (via === 'part_marks' && kind === 'step_off') return T('도면 미완료 — 완료 취소 처리');
  if ((kind === 'remove' || kind === 'release') && target && target !== by) return removedText(target, by);
  const instead = holder && holder !== by ? `(${T('{name} 대신', { name: holder })})` : '';
  return [by, instead, wordOf(item)].filter(Boolean).join(' ');
}

/** `before` 는 바로 앞 기록의 때다. */
export const logLine = (item: LogItem, before: Date | null): string => (
  eventText(item, item.by_name || '') + whenText(koreanTime(item.at), before));
