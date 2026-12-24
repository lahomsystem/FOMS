/** 네이버 정산 탭이 서버를 부르는 길. 실패하면 화면에 그대로 보일 글을 담아 던진다. */

/** 서버가 거절했다. `message` 는 직원이 읽는 글이다. */
export class Refused extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

/** 서버 답의 바깥 모양. 내용은 `data` 에 들어 있다. */
export interface Envelope<T> {
  success?: boolean;
  data?: T | null;
  error?: unknown;
  message?: unknown;
}

function refusalText(response: Response, body: Envelope<unknown> | null): string {
  if (response.status === 403) return '이 화면을 볼 권한이 없습니다. 회계팀 권한을 관리자에게 요청하세요.';
  if (response.status === 401 || response.redirected) {
    return '로그인이 풀렸습니다. 페이지를 새로고침한 뒤 다시 시도하세요.';
  }
  const reason = body?.error || body?.message;
  return reason ? String(reason) : `서버 응답 오류 (HTTP ${response.status})`;
}

async function call<T>(url: string, options: RequestInit): Promise<{ response: Response; body: Envelope<T> | null }> {
  const response = await fetch(url, { credentials: 'same-origin', ...options });
  // JSON 이 아닌 답(점검 화면 따위)은 내용이 없는 것으로 본다.
  const body = await response.json().catch(() => null) as Envelope<T> | null;
  return { response, body };
}

export async function getData<T>(url: string): Promise<T> {
  const { response, body } = await call<T>(url, { headers: { Accept: 'application/json' } });
  if (response.ok && body?.success === true && body.data) return body.data;
  throw new Refused(refusalText(response, body), response.status);
}

/** 위조 요청을 막는 표시는 셸이 `fetch` 에 붙여 주므로 여기서 적지 않는다. */
export async function postData<T>(url: string, payload: Record<string, string>): Promise<T | null> {
  const { response, body } = await call<T>(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(payload),
  });
  if (response.ok && body?.success === true) return body.data ?? null;
  throw new Refused(refusalText(response, body), response.status);
}

/** 서버가 거절했으면 그 까닭을, 연결이 끊겼으면 `offline` 을 돌려준다. */
export function reasonOf(error: unknown, offline: string): string {
  return error instanceof Refused ? error.message : offline;
}

/** 주소에 조건을 차례대로 붙인다. */
export function withQuery(base: string, values: Readonly<Record<string, string | number>>): string {
  const query = Object.entries(values).map(([name, value]) => `${name}=${encodeURIComponent(value)}`).join('&');
  return `${base}${base.includes('?') ? '&' : '?'}${query}`;
}
