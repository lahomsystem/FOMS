/** 단가표 서버에 묻고 답을 읽는다. 실패하면 까닭과 고칠 곳 목록을 함께 돌려준다. */

const OFFLINE = '서버에 닿지 못했습니다. 인터넷 연결을 확인해 주세요.';
const UNREADABLE = '서버 응답을 읽지 못했습니다. 잠시 뒤 다시 해 주세요.';
const REFUSED = '처리하지 못했습니다.';

interface Envelope {
  success?: boolean;
  data?: unknown;
  error?: string;
}

export type Reply<T> =
  | { ok: true; data: T }
  | { ok: false; status?: number; error: string; errors?: string[] };

async function send(url: string, init: RequestInit): Promise<Response | null> {
  try {
    return await fetch(url, { credentials: 'same-origin', ...init, headers: { Accept: 'application/json', ...init.headers } });
  } catch {
    return null;
  }
}

/** 로그인 화면처럼 JSON 이 아닌 답은 null 이다. */
async function readBody(response: Response): Promise<Envelope | null> {
  try {
    const body: unknown = await response.json();
    return typeof body === 'object' ? body : null;
  } catch {
    return null;
  }
}

function refusal(response: Response, body: Envelope): Reply<never> {
  const details = body.data as { errors?: string[] } | null | undefined;
  return { ok: false, status: response.status, error: body.error || REFUSED, errors: details?.errors };
}

export async function requestJson<T>(url: string, init: RequestInit = {}): Promise<Reply<T>> {
  const response = await send(url, init);
  if (!response) return { ok: false, error: OFFLINE };
  const body = await readBody(response);
  if (!body) return { ok: false, error: UNREADABLE };
  if (!response.ok || !body.success) return refusal(response, body);
  return { ok: true, data: (body.data || {}) as T };
}
