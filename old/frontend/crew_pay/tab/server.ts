/** 서버를 부르고 답을 통째로 준다. 저장이 거절되면 부른 쪽이 상태 번호와 답을 함께 본다. */

import type { Envelope } from '../../shell/api';

export const OFFLINE = '연결이 끊겼습니다. 잠시 뒤 다시 해 주세요.';
const NOT_ALLOWED = '회계팀과 관리자만 볼 수 있습니다.';
const FAILED = '불러오지 못했습니다. 잠시 뒤 다시 해 주세요.';

/** 요청이 실패했다. `message` 는 직원이 읽는 글이고, 연결이 끊겼으면 `status` 가 0 이다. */
export class RequestFailed extends Error {
  constructor(message: string, readonly status: number, readonly body: Envelope<unknown> | null = null) {
    super(message);
  }
}

function refusalText(status: number, body: Envelope<unknown> | null): string {
  const reason = body?.error || body?.message;
  if (reason) return String(reason);
  return status === 403 ? NOT_ALLOWED : FAILED;
}

function optionsOf(method: string, payload: object | undefined): RequestInit {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (!payload) return { method, credentials: 'same-origin', headers };
  headers['Content-Type'] = 'application/json';
  return { method, credentials: 'same-origin', headers, body: JSON.stringify(payload) };
}

/** 위조 요청을 막는 표시는 셸이 `fetch` 에 붙여 주므로 여기서 적지 않는다. */
export async function request<T>(method: string, url: string, payload?: object): Promise<Envelope<T>> {
  const response = await fetch(url, optionsOf(method, payload)).catch(() => {
    throw new RequestFailed(OFFLINE, 0);
  });
  const body = await response.json().catch(() => null) as Envelope<T> | null;
  if (response.ok && body?.success === true) return body;
  throw new RequestFailed(refusalText(response.status, body), response.status, body);
}
