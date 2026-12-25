/** 재시공 주소를 부른다. 답을 받아들일지는 화면마다 조금씩 달라서 부르는 쪽이 정한다. */

export interface Answer<T> {
  success?: boolean;
  data?: T | null;
  message?: string;
  error?: string;
}

export const OFFLINE = '인터넷 연결을 확인해 주세요';

export function remakeUrl(orderId: string, action = ''): string {
  return `/api/orders/${encodeURIComponent(orderId)}/remake${action}`;
}

/** 겹치지 않는 열쇠. 같은 저장이 두 번 닿아도 서버가 한 번만 처리한다. */
export function newKey(name: string): string {
  return `${name}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

export function post(url: string, headers: Record<string, string>, payload: object): Promise<Response> {
  return fetch(url, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', ...headers },
    body: JSON.stringify(payload),
  });
}

/** JSON 이 아닌 답(점검 화면 따위)이면 null 이다. */
export async function bodyOf<T>(response: Response): Promise<Answer<T> | null> {
  return response.json().catch(() => null) as Promise<Answer<T> | null>;
}

/** 서버가 받아들였는지 적힌 답만 그대로 돌려준다. 그 밖의 답은 `refused`, 끊겼으면 끊겼다는 글을 까닭으로 적는다. */
export async function settle<T>(request: Promise<Response>, refused: string): Promise<Answer<T>> {
  try {
    const body = await bodyOf<T>(await request);
    return typeof body?.success === 'boolean' ? body : { success: false, error: refused };
  } catch {
    return { success: false, error: `${OFFLINE}.` };
  }
}
