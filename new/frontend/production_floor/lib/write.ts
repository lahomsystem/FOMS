/** 첫 화면과 작업 시트가 저장을 부탁하는 자리. 실패해도 던지지 않으므로 부르는 쪽은 `ok` 를 보면 된다. */

import { reasonText } from '../../shell/api';

export const OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';

const CHANGED_FIRST = '다른 사람이 먼저 바꿨어요. [다시 받기]를 눌러 주세요.';

/** `data` 는 서버가 보낸 답 전체다. 답이 없었으면 비어 있고 `status` 는 0 이다. */
export interface Written<T> {
  ok: boolean;
  /** 'ok' · 'network' · 'timeout' · 'malformed' · 'error' 와 거절한 상태 번호('409' 따위). */
  kind: string;
  status: number;
  data: Partial<T>;
  message: string;
}

interface Refusal {
  success?: boolean;
  error?: string;
  message?: string;
}

type Writers = Window & {
  fomsMutationFetch?: <T>(url: string, options: RequestInit) => Promise<Written<T>>;
  fomsWriteFetch?: typeof fetch;
};

/** 공용 저장 함수가 실리지 않은 화면에서 답을 같은 꼴로 정리한다. */
async function sendPlainly<T>(url: string, options: RequestInit, unreadable: string): Promise<Written<T>> {
  try {
    const response = await ((window as Writers).fomsWriteFetch ?? fetch)(url, options);
    const { status } = response;
    const body = await response.json().catch(() => null) as (Partial<T> & Refusal) | null;
    const otherwise = status === 409 ? CHANGED_FIRST : '';
    if (!body) return { ok: false, kind: 'malformed', status, data: {}, message: unreadable || otherwise };
    const ok = response.ok && body.success !== false;
    return { ok, kind: ok ? 'ok' : 'error', status, data: body, message: reasonText(body.error) || body.message || otherwise };
  } catch {
    return { ok: false, kind: 'network', status: 0, data: {}, message: OFFLINE };
  }
}

/** `unreadable` 은 공용 저장 함수가 없는 화면에서 답을 읽지 못했을 때의 글이다. */
export function write<T = Record<string, unknown>>(
  url: string, body: object, unreadable = '', headers: Record<string, string> = {},
): Promise<Written<T>> {
  const options: RequestInit = {
    method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', ...headers }, body: JSON.stringify(body),
  };
  const { fomsMutationFetch } = window as Writers;
  return fomsMutationFetch ? fomsMutationFetch<T>(url, options) : sendPlainly<T>(url, options, unreadable);
}
