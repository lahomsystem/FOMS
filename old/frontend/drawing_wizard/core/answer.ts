/** 서버의 답을 읽는 타입과 도우미. */

/** 서버가 준 글. JSON 이 아니었으면 `success` 가 거짓이고 까닭만 들어 있다. */
export interface Answer<T = unknown> {
  success?: boolean;
  data?: T | null;
  message?: string;
  error?: unknown;
}

/** `jsonFetch` 가 돌려주는 것. */
export interface Reply<A extends Answer = Answer> { status: number; data: A }

export function succeeded(r: Reply): boolean { return r.status === 200 && !!r.data.success; }

/** 잘 받은 답의 알맹이. 실패했거나 비어 있으면 null 이다. */
export function dataOf<T>(r: Reply<Answer<T>>): T | null { return (succeeded(r) && r.data.data) || null; }
