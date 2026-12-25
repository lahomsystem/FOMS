/** 영업 수수료 탭의 JSON 요청. 실패는 모두 `RequestError` 하나로 던져 부르는 쪽이 try/catch 하나로 받는다. */

import { NETWORK_MESSAGE } from './words';

export interface Reply<T> {
  success?: boolean;
  data?: T;
  error?: unknown;
  message?: unknown;
}

export class RequestError extends Error {
  /** 끊긴 요청은 0 이다. */
  readonly status: number;
  readonly body: Reply<unknown> | null;

  constructor(message: string, status: number, body: Reply<unknown> | null = null) {
    super(message);
    this.status = status;
    this.body = body;
  }
}

function reasonOf(response: Response, body: Reply<unknown> | null): string {
  if (body && (body.error || body.message)) return String(body.error || body.message);
  if (response.status === 403) return '회계팀과 관리자만 할 수 있어요.';
  return '불러오지 못했어요. 잠시 뒤 다시 해 주세요.';
}

async function send(method: string, url: string, payload: unknown): Promise<Response> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  const options: RequestInit = { method, credentials: 'same-origin', headers };
  if (payload !== undefined) {
    headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(payload);
  }
  try {
    return await fetch(url, options);
  } catch {
    throw new RequestError(NETWORK_MESSAGE, 0);
  }
}

export async function request<T = unknown>(method: string, url: string, payload?: unknown): Promise<Reply<T>> {
  const response = await send(method, url, payload);
  let body: Reply<T> | null = null;
  try {
    body = (await response.json()) as Reply<T> | null;
  } catch {
    body = null;
  }
  if (!response.ok || !body || body.success !== true) {
    throw new RequestError(reasonOf(response, body), response.status, body);
  }
  return body;
}
