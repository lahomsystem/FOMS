/**
 * 한 번 고른 답을 기억한다.
 * 보류를 어떻게 할지 고른 뒤에 다른 까닭으로 막히면, 부른 쪽이 관리자 사유 같은 값을 더해 다시 보낸다. 그때 같은 것을 또 묻지 않는다.
 */
import type { Choice } from '../lib/types';
import { urlOf, valuesOf, type Args, type Values } from './request';

const KEPT_FOR = 5 * 60e3;
const KEY = 'idempotency_key';

let kept: { url: string; values: Values; choice: Choice; until: number } | null = null;

export function remember(args: Args, choice: Choice): void {
  kept = { url: urlOf(args), values: valuesOf(args) ?? {}, choice, until: Date.now() + KEPT_FOR };
}

/** 앞서 고른 요청에 값만 더한 것이면 그때의 답을 꺼낸다. 똑같은 요청은 단추를 새로 누른 것이므로 다시 묻는다. */
export function recall(args: Args): Choice | null {
  const before = kept;
  kept = null;
  const now = valuesOf(args);
  if (!before || !now || before.url !== urlOf(args) || Date.now() > before.until) return null;
  const hasAll = Object.entries(before.values).every(([name, value]) => name === KEY || JSON.stringify(now[name]) === JSON.stringify(value));
  const hasMore = Object.keys(now).some((name) => name !== KEY && !(name in before.values));
  return hasAll && hasMore ? before.choice : null;
}
