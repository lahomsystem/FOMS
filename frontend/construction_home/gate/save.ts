/** 완료 확인 창이 서버에 보내는 저장과, 실패했을 때 직원에게 보일 글. */

import { Refused } from '../../shell/api';
import { ask } from '../../shell/hub';
import { send } from '../../shell/send';
import type { SendOptions, SendResult } from '../../shell/send';

const JSON_HEADERS = { 'Content-Type': 'application/json' };

export function orderUrl(orderId: string, rest: string): string {
  return `/api/orders/${encodeURIComponent(orderId)}/${rest}`;
}

export function jsonPost(body: object): SendOptions {
  return { method: 'POST', credentials: 'same-origin', headers: JSON_HEADERS, body: JSON.stringify(body) };
}

/**
 * 공용 저장 스크립트가 실려 있으면 그 글을 그대로 쓴다. 아직 없으면 `send` 가 까닭을 다 적어 주지 못해 여기서 채운다.
 * 받아들였다는데 와야 할 것이 빠진 답에도 쓴다. 그때도 서버가 적은 글이 있으면 보인다.
 */
export function failureText({ kind, status, data, message }: SendResult<object>): string {
  if (ask('fomsMutationFetch')) return message;
  if (kind === 'network') return '네트워크 오류가 발생했습니다.';
  const { error, message: note } = data as { error?: unknown; message?: unknown };
  const reason = message || error || note;
  if (reason) return String(reason);
  return Object.keys(data).length ? `HTTP ${status}` : '서버 응답을 해석하지 못했습니다.';
}

/** 서버가 적은 까닭이 있으면 그 글을, 없으면 `fallback` 을 보인다. */
export function errorText(error: unknown, fallback: string): string {
  return (error instanceof Refused && error.message) || fallback;
}

/** 올려 둔 첨부를 증빙(시공 전 · 시공 후 · 서명)에 넣고, 바뀐 증빙 묶음을 돌려준다. `product` 는 사진을 올린 제품 칸이다. */
export async function registerEvidence(orderId: string, kind: string, attachmentId: unknown, product = ''): Promise<unknown> {
  const body = { kind, attachment_id: attachmentId, ...(product && { item_ref: product }) };
  const result = await send<{ data?: unknown }>(orderUrl(orderId, 'construction/evidence'), jsonPost(body));
  if (!result.ok) throw new Refused(failureText(result), result.status);
  return result.data.data || {};
}
