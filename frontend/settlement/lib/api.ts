/** 서버를 부르고, 답이 쓸 만한지 한 곳에서 가린다. */

export type Reply<T> =
  | { ok: true; data: T }
  | { ok: false; status: number; message: string };

interface Envelope<T> {
  success?: boolean;
  data?: T | null;
  error?: unknown;
}

const OFFLINE = '집계 서버에 연결하지 못했습니다. 네트워크를 확인한 뒤 다시 시도하세요.';

/** 연결이 끊겨 답을 받지 못했다. `status` 가 0 이다. */
export function offlineReply(message: string = OFFLINE): { ok: false; status: number; message: string } {
  return { ok: false, status: 0, message };
}

/** JSON 이 아닌 답(점검 화면 따위)이면 null 이다. */
async function readEnvelope<T>(response: Response): Promise<Envelope<T> | null> {
  try {
    return (await response.json()) as Envelope<T> | null;
  } catch {
    return null;
  }
}

/** JSON 을 받아 온다. 실패도 던지지 않고 답으로 돌려주므로, 부른 곳은 `ok` 만 보면 된다. */
export async function getJson<T>(url: string): Promise<Reply<T>> {
  let response: Response;
  try {
    response = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
  } catch {
    return offlineReply();
  }
  const body = await readEnvelope<T>(response);
  if (response.ok && body?.success === true && body.data) return { ok: true, data: body.data };
  const message = body?.error ? String(body.error) : `서버 응답 오류 (HTTP ${response.status})`;
  return { ok: false, status: response.status, message };
}
