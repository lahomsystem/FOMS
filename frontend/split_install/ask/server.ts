/** 차수를 읽고 고른 도면을 저장한다. */
import { reasonText, type Envelope } from '../../shell/api';
import type { OrderSplit } from './types';

/** `split` 이 null 이면 분할시공이 아닌 주문이다. */
export type Answer =
  | { ok: true; split: OrderSplit | null }
  | { ok: false; status: number; message: string };

/** 저장을 마친 직원이 화면을 떠나지 못하고 기다리는 일이 없게 한다. */
const READ_LIMIT = 6000;
/** 저장은 끊긴 줄 알고 다시 누르지 않게 더 오래 기다린다. */
const SAVE_LIMIT = 15000;

async function call(url: string, options: RequestInit, limit: number, offline: string): Promise<Answer> {
  const waiting = new AbortController();
  const timer = window.setTimeout(() => waiting.abort(), limit);
  try {
    const response = await fetch(url, { credentials: 'same-origin', signal: waiting.signal, ...options });
    const body = await response.json().catch(() => null) as Envelope<OrderSplit> | null;
    if (response.ok && body?.success) return { ok: true, split: body.data ?? null };
    return { ok: false, status: response.status, message: reasonText(body?.error) || `처리하지 못했습니다. 잠시 뒤 다시 해 주세요. (${response.status})` };
  } catch {
    return { ok: false, status: 0, message: offline };
  } finally {
    window.clearTimeout(timer);
  }
}

export function readSplit(orderId: number): Promise<Answer> {
  return call(`/api/orders/${orderId}/split`, { headers: { Accept: 'application/json' }, cache: 'no-store' }, READ_LIMIT,
    '인터넷 연결이 끊겨 도면을 불러오지 못했습니다. 다시 눌러 주세요.');
}

/** 그날 시공할 도면을 저장한다. 창이 본 번호를 함께 보내야 그사이 바뀐 주문에 잘못 저장하지 않는다. */
export function saveDrawings(split: OrderSplit, day: string, keys: readonly string[]): Promise<Answer> {
  return call(`/api/orders/${split.order_id}/split/drawings`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'If-Match': String(split.mutation_version) },
    body: JSON.stringify({ day, keys }),
  }, SAVE_LIMIT, '인터넷 연결이 끊겨 저장하지 못했습니다. 다시 눌러 주세요.');
}
