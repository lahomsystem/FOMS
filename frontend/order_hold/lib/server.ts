/** 보류 주소를 부른다. 주소의 앞부분은 화면이 적어 주므로 협력사 화면에서도 그대로 쓴다. */
import { reasonText, type Envelope } from '../../shell/api';
import type { OrderHold } from './types';

export type Answer =
  | { ok: true; order: OrderHold }
  /** 그사이 주문이 바뀌었으면 `latest` 에 최신 값이 들어 있다. */
  | { ok: false; message: string; latest: OrderHold | null };

const place = (): DOMStringMap => document.getElementById('order-hold-root')?.dataset ?? {};

export const isPartner = (): boolean => place().side === 'partner';

const urlOf = (orderId: number): string => `${place().api ?? '/api/orders/'}${orderId}/hold`;

async function call(url: string, options: RequestInit, offline: string): Promise<Answer> {
  try {
    const response = await fetch(url, { credentials: 'same-origin', ...options });
    const body = await response.json().catch(() => null) as (Envelope<OrderHold> & { code?: string }) | null;
    if (response.ok && body?.success && body.data) return { ok: true, order: body.data };
    const message = reasonText(body?.error) || `처리하지 못했습니다. 잠시 뒤 다시 해 주세요. (${response.status})`;
    return { ok: false, message, latest: (body?.code === 'HOLD_CHANGED' && body.data) || null };
  } catch {
    return { ok: false, message: offline, latest: null };
  }
}

export function readHold(orderId: number): Promise<Answer> {
  return call(urlOf(orderId), { headers: { Accept: 'application/json' }, cache: 'no-store' }, '인터넷 연결이 끊겨 주문을 불러오지 못했습니다. 다시 눌러 주세요.');
}

export type Saving = 'hold' | 'more' | 'free';

export function saveHold(saving: Saving, orderId: number, body: object): Promise<Answer> {
  const url = saving === 'free' ? `${urlOf(orderId)}/release` : urlOf(orderId);
  return call(url, {
    method: saving === 'more' ? 'PATCH' : 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(body),
  }, '인터넷 연결이 끊겨 저장하지 못했습니다. 다시 눌러 주세요.');
}
