/** 앱이 모은 획 요약을 서버의 펜 기록으로 보낸다. 서버는 한 칸만 틀려도 묶음을 통째로 버리므로 틀린 칸을 먼저 뺀다. */
import { write } from '../lib/write';
import { type AppMessage, jsonHeaders } from './native-app';

const NAME = /^[a-z]{1,8}$/;
const WORD = /^[a-z0-9_.-]{1,24}$/;
const NAMES_MAX = 40;
const NUMBERS_MAX = 64;
const LARGEST = 1e6;
/** 서버가 한 번에 받는 획의 수. */
const AT_ONCE = 20;

type Value = number | string | number[];

const isNumber = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value) && Math.abs(value) <= LARGEST;
const isWord = (value: unknown): value is string => typeof value === 'string' && WORD.test(value);

/** 서버가 받지 않는 값이면 null 이다. */
function cleanValue(value: unknown): Value | null {
  if (typeof value === 'boolean') return value ? 1 : 0;
  if (isNumber(value) || isWord(value)) return value;
  return Array.isArray(value) && value.length <= NUMBERS_MAX && value.every(isNumber) ? value : null;
}

/** 남는 칸이 없으면 null 이다. */
function cleanStroke(stroke: unknown): Record<string, Value> | null {
  if (!stroke || typeof stroke !== 'object' || Array.isArray(stroke)) return null;
  const kept = Object.entries(stroke)
    .flatMap(([name, value]): [string, Value][] => {
      const clean = NAME.test(name) ? cleanValue(value) : null;
      return clean === null ? [] : [[name, clean]];
    })
    .slice(0, NAMES_MAX);
  return kept.length ? Object.fromEntries(kept) : null;
}

/** 진단일 뿐이라 보내지 못해도 알리지 않는다. */
export function sendDiag({ strokes }: AppMessage, app: unknown): void {
  if (!Array.isArray(strokes)) return;
  const list = strokes.map(cleanStroke).filter(Boolean);
  const dev = { src: 'app', ...(isWord(app) && { app }) };
  const headers = jsonHeaders();
  for (let from = 0; from < list.length; from += AT_ONCE) {
    write('/api/production/pen-log', { dev, strokes: list.slice(from, from + AT_ONCE) }, '', headers).catch(() => undefined);
  }
}
