/** 주문 화면이 서버를 부르고 답의 내용을 꺼낸다. 위조 요청을 막는 표시는 화면 틀이 `fetch` 에 붙여 준다. */

interface Answer<T> { success?: boolean; data?: T | null; error?: unknown }

const TRY_LATER = '지금은 처리할 수 없습니다. 잠시 뒤 다시 시도해 주세요.';

/**
 * 서버가 거절하면 적어 준 까닭을, 적힌 것이 없거나 JSON 이 아닌 답이면 `fallback` 을 오류로 던진다.
 * 연결이 끊기면 브라우저가 낸 오류가 그대로 나간다.
 */
export async function call<T>(url: string, options: RequestInit = {}, fallback = TRY_LATER): Promise<T> {
  const response = await fetch(url, { credentials: 'same-origin', ...options });
  const answer = await response.json().catch(() => null) as Answer<T> | null;
  if (!answer?.success) throw new Error(String(answer?.error || fallback));
  return answer.data ?? {} as T;
}

export function postJson<T>(url: string, body: object, fallback?: string): Promise<T> {
  return call<T>(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }, fallback);
}
