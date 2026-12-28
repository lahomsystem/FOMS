/** 저장을 보낸다. 실패해도 던지지 않으므로 부르는 쪽은 `ok` 만 보면 된다. */

import { reasonText } from './api';

export interface SendOptions extends Omit<RequestInit, 'headers'> {
  headers?: Record<string, string>;
  timeoutMs?: number;
  /** 끊겼을 때 기기에 모아 두지 않는다. 직원이 다시 누른다. */
  queue?: never;
}

type FailureKind = 'timeout' | 'network' | 'malformed' | '403' | '409' | '428' | 'error';

/** `data` 는 서버가 보낸 답 전체다. 답이 없었으면 비어 있고 `status` 는 0 이다. */
export type SendResult<T> =
  | { ok: true; kind: 'ok'; status: number; data: T; message: string }
  | { ok: false; kind: FailureKind; status: number; data: Partial<T>; message: string };

/** 서버가 거절할 때 까닭을 적는 자리. */
interface Refusal {
  success?: boolean;
  error?: unknown;
  message?: unknown;
}

type WithSender = Window & { fomsMutationFetch?: <T>(url: string, options: SendOptions) => Promise<SendResult<T>> };

function newKey(): string {
  // randomUUID 는 크롬 92 · 사파리 15.4 부터 있다.
  if (typeof window.crypto?.randomUUID === 'function') return window.crypto.randomUUID();
  return `send-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

/** 부르는 쪽이 머리글이나 본문에 열쇠를 적었는지 본다. 서버는 머리글을 먼저 보므로 본문에 적은 것도 덮으면 안 된다. */
function hasKey({ headers = {}, body }: SendOptions): boolean {
  if (Object.keys(headers).some((name) => name.toLowerCase() === 'idempotency-key')) return true;
  if (body instanceof FormData) return body.has('idempotency_key');
  return typeof body === 'string' && body.includes('"idempotency_key"');
}

/** 공용 저장 스크립트가 아직 실리지 않았을 때 바로 보낸다. */
async function sendDirectly<T extends object>(url: string, options: SendOptions): Promise<SendResult<T>> {
  try {
    const response = await fetch(url, options);
    const { status } = response;
    const body = await response.json().catch(() => null) as (T & Refusal) | null;
    if (body && response.ok && body.success !== false) return { ok: true, kind: 'ok', status, data: body, message: '' };
    return { ok: false, kind: 'error', status, data: body ?? {}, message: reasonText(body?.error) || reasonText(body?.message) };
  } catch {
    return { ok: false, kind: 'network', status: 0, data: {}, message: '네트워크 오류가 발생했습니다. 다시 시도하세요.' };
  }
}

/** 같은 저장이 두 번 닿아도 한 번만 처리되게 열쇠를 붙여 보낸다. 다시 보낼 때 같은 열쇠를 쓰려면 `headers` 에 직접 적는다. */
export function send<T extends object = Record<string, unknown>>(url: string, options: SendOptions = {}): Promise<SendResult<T>> {
  const keyed = hasKey(options) ? options : { ...options, headers: { ...options.headers, 'Idempotency-Key': newKey() } };
  const { fomsMutationFetch } = window as WithSender;
  return fomsMutationFetch ? fomsMutationFetch<T>(url, keyed) : sendDirectly<T>(url, keyed);
}
