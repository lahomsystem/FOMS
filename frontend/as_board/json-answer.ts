/** 저장하거나 찾은 뒤 서버가 준 답을 읽는다. */

export interface AnswerBody {
  success?: boolean;
  message?: string;
  error?: string;
  code?: string;
  existing_visit_date?: string;
  ref_date?: string;
}

export interface JsonAnswer<Body extends AnswerBody = AnswerBody> {
  ok: boolean;
  status: number;
  data: Body;
}

/**
 * 답을 글로 받아 JSON 으로 바꾼다. 로그인이 풀리면 HTML 이 오는데, 그때도 멈추지 않고
 * 상태 번호를 담은 실패 답으로 돌려줘서 누른 사람이 까닭을 볼 수 있게 한다.
 */
export async function parseJsonResponse<Body extends AnswerBody>(res: Response): Promise<JsonAnswer<Body>> {
  const text = await res.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }
  if (!data || typeof data !== 'object') data = { success: false, message: `서버 응답 오류 (${res.status})` };
  return { ok: res.ok, status: res.status, data: data as Body };
}

export async function postJson(url: string, body: object): Promise<JsonAnswer> {
  return parseJsonResponse(await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    credentials: 'same-origin',
    body: JSON.stringify(body),
  }));
}

export const succeeded = (answer: JsonAnswer): boolean => answer.ok && answer.data.success === true;

/** 답에 적힌 실패 까닭. 없으면 `fallback` 이다. */
export const failureText = (answer: JsonAnswer, fallback: string): string =>
  String(answer.data.message || answer.data.error || fallback);
