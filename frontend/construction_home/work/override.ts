/** PC 처리 단추들의 저장 요청과, 거절당했을 때 관리자가 까닭을 적고 그대로 진행하는 길. */

import { ask } from '../../shell/hub';

const JSON_HEADERS = { 'Content-Type': 'application/json' };

/** 처리 단추들이 받는 답. 거절이면 `message` 나 `error` 에 까닭이 있다. */
export interface Answer {
  success?: boolean;
  message?: unknown;
  error?: unknown;
  code?: string;
  data?: unknown;
  /** 보류한 주문이라 물었더니 그냥 닫았다. */
  left_as_is?: boolean;
}

interface OverrideScript {
  retry?: (request: {
    url: string; method: 'POST'; headers: Record<string, string>; body: object; code: string; message: unknown;
  }) => Promise<{ data?: Answer | null } | null>;
}

/** 공용 저장은 되풀이를 막는 열쇠를 붙이고 15초가 지나면 끊는다. 이 요청들은 그러지 않던 것이라 따로 보낸다. */
export function postJson(url: string, body?: object): Promise<Response> {
  return fetch(url, { method: 'POST', headers: JSON_HEADERS, body: body && JSON.stringify(body) });
}

/** 관리자가 아니거나 관리자도 넘길 수 없는 거절이면 창이 뜨지 않고, 처음 답이 그대로 남는다. */
async function askAdminOverride(url: string, body: object, refusal: Answer, fallbackCode: string): Promise<Answer> {
  const script = ask<OverrideScript>('FomsAdminOverride');
  if (typeof script?.retry !== 'function') return refusal;
  const again = await script.retry({
    url,
    method: 'POST',
    headers: JSON_HEADERS,
    body,
    code: refusal.code || fallbackCode,
    message: refusal.message || refusal.error || '',
  });
  return again?.data || refusal;
}

/** 보내 보고, 거절이면 관리자에게 그대로 진행할지 묻는다. `codeOf` 는 서버가 거절 번호를 적지 않았을 때 쓸 번호를 준다. */
export async function postOrOverride(url: string, body?: object, codeOf: (refusal: Answer) => string = () => ''): Promise<Answer> {
  const answer = await (await postJson(url, body)).json() as Answer;
  return answer.success ? answer : askAdminOverride(url, body ?? {}, answer, codeOf(answer));
}
