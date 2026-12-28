/** 서버를 부르고 답이 쓸 만한지 가린다. 거절당했을 때와 연결이 끊겼을 때의 글은 화면마다 달라서 부르는 쪽이 정한다. */

/** 서버 답의 바깥 모양. 내용은 `data` 에 들어 있다. */
export interface Envelope<T> {
  success?: boolean;
  data?: T | null;
  error?: unknown;
  message?: unknown;
}

/** 서버가 거절했을 때 직원에게 보일 글을 정한다. JSON 이 아닌 답이면 `body` 가 null 이다. */
export type RefusalText = (response: Response, body: Envelope<unknown> | null) => string;

export type Reply<T> =
  | { ok: true; data: T }
  | { ok: false; status: number; message: string };

/** 서버가 답은 했지만 받아들이지 않았다. `message` 는 직원이 읽는 글이다. */
export class Refused extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

/** 서버가 적은 까닭에서 직원이 읽을 글을 꺼낸다. 글로 올 때도 있고 `{code, message}` 로 올 때도 있다. 글이 없으면 빈 글이다. */
export function reasonText(reason: unknown): string {
  const text = reason && typeof reason === 'object' ? (reason as { message?: unknown }).message : reason;
  return text ? String(text) : '';
}

/** 서버가 적어 준 까닭. 적힌 것이 없으면 상태 번호를 적는다. */
export function reasonOrStatus(reason: unknown, response: Response): string {
  return reasonText(reason) || `서버 응답 오류 (HTTP ${response.status})`;
}

async function call<T>(url: string, options: RequestInit): Promise<{ response: Response; body: Envelope<T> | null }> {
  const response = await fetch(url, { credentials: 'same-origin', ...options });
  // JSON 이 아닌 답(점검 화면 따위)은 내용이 없는 것으로 본다.
  const body = await response.json().catch(() => null) as Envelope<T> | null;
  return { response, body };
}

/** 자료를 받아 온다. 서버가 거절했거나 자료가 비었으면 `Refused` 를 던진다. */
export async function getData<T>(url: string, refusalText: RefusalText): Promise<T> {
  const { response, body } = await call<T>(url, { headers: { Accept: 'application/json' } });
  if (response.ok && body?.success === true && body.data) return body.data;
  throw new Refused(refusalText(response, body), response.status);
}

/** 답을 통째로 받아 온다. 내용을 `data` 에 담지 않고 답의 바깥 칸에 늘어놓는 옛 주소에 쓴다. `success` 칸이 없으면 받아들인 것으로 본다. */
export async function getWhole<T extends object>(url: string, refusalText: RefusalText): Promise<T> {
  const { response, body } = await call<unknown>(url, { headers: { Accept: 'application/json' } });
  if (response.ok && body && body.success !== false) return body as T;
  throw new Refused(refusalText(response, body), response.status);
}

/** 저장을 부탁한다. 위조 요청을 막는 표시는 셸이 `fetch` 에 붙여 주므로 여기서 적지 않는다. */
export async function postData<T>(url: string, payload: object, refusalText: RefusalText): Promise<T | null> {
  const { response, body } = await call<T>(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(payload),
  });
  if (response.ok && body?.success === true) return body.data ?? null;
  throw new Refused(refusalText(response, body), response.status);
}

/** 자료를 받아 오되 실패도 던지지 않고 답으로 돌려준다. 연결이 끊겼으면 `status` 가 0 이다. */
export async function getReply<T>(url: string, refusalText: RefusalText, offline: string): Promise<Reply<T>> {
  try {
    return { ok: true, data: await getData<T>(url, refusalText) };
  } catch (error) {
    return { ok: false, status: error instanceof Refused ? error.status : 0, message: reasonOf(error, offline) };
  }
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
