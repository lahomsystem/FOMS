/** 맡은 날과 담당이 바뀐 때를 적는 글. 기기 시계는 틀릴 수 있어 서버가 준 오늘과 시각으로만 센다. */

import { attr } from '../lib/dom';
import { cfg } from '../lib/home';

const DAY_MS = 864e5;
const KST_MS = 9 * 36e5;

/** `연-월-일` 꼴의 날을 하루에 1씩 느는 수로 바꾼다. 날이 아니면 null 이다. */
function dayNumber(day: string): number | null {
  const found = /^(\d{4})-(\d{2})-(\d{2})$/.exec(day);
  return found ? Date.UTC(Number(found[1]), Number(found[2]) - 1, Number(found[3])) / DAY_MS : null;
}

const today = (): number | null => dayNumber(String(cfg.today ?? ''));

/** 한국 시각을 UTC 칸에 담은 날짜. 읽을 때는 `getUTC…` 로 읽는다. */
function kst(iso: string): Date | null {
  const time = Date.parse(iso);
  return Number.isNaN(time) ? null : new Date(time + KST_MS);
}

const monthDay = (date: Date): string => `${date.getUTCMonth() + 1}/${date.getUTCDate()}`;

const twoDigits = (value: number): string => String(value).padStart(2, '0');

const hourMinute = (date: Date): string => `${twoDigits(date.getUTCHours())}:${twoDigits(date.getUTCMinutes())}`;

export function isBeforeToday(day: string): boolean {
  const picked = dayNumber(day);
  const now = today();
  return picked !== null && now !== null && picked < now;
}

/** 오늘보다 먼저 맡았으면 언제부터인지. 오늘 맡았거나 날을 모르면 빈 글이다. */
export function sinceText(pickedDay: string): string {
  if (!isBeforeToday(pickedDay)) return '';
  if (Number(today()) - Number(dayNumber(pickedDay)) === 1) return '어제부터';
  const [, month, day] = pickedDay.split('-');
  return `${Number(month)}/${Number(day)}부터`;
}

/** 누구에게서 언제 넘어왔는지. */
export function handedText(from: string, at: string): string {
  if (!from) return '';
  const head = `${from}에서 바뀜`;
  const date = kst(at);
  if (!date) return head;
  const gap = Number(today()) - Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()) / DAY_MS;
  if (gap <= 0) return `${head} ${hourMinute(date)}`;
  return gap === 1 ? `${head} · 어제` : `${head} · ${monthDay(date)}`;
}

export function sinceAt(iso: string): string {
  const date = kst(iso);
  return date ? `${monthDay(date)} ${hourMinute(date)}` : '';
}

/** 작업 중인 카드의 둘째 줄. 담당이 바뀌었으면 그것을, 아니면 언제부터인지를 적는다. */
export function heldNote(card: Element): string {
  if (attr(card, 'data-state') !== 'need') return '';
  return handedText(attr(card, 'data-handed-from'), attr(card, 'data-handed-at')) || sinceText(attr(card, 'data-picked-day'));
}
