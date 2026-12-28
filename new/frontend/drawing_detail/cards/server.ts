/** 작업실 상세의 카드들이 서버에 부탁하고 답을 읽는다. */
import { reasonText } from '../../shell/api';

/** 서버가 일을 마쳤는지와, 거절했으면 그 까닭을 적는 자리. */
interface Verdict {
  success?: boolean;
  message?: unknown;
  error?: unknown;
}

/** 연결이 끊겼으면 `isCut` 이 참이고, 답이 JSON 이 아니면 `body` 가 null 이다. */
export interface Answer<T> {
  body: (T & Verdict) | null;
  isCut: boolean;
}

/** 부탁하고 답을 기다린다. 연결이 끊겨도 던지지 않는다. */
export async function askServer<T extends object>(url: string, options: RequestInit): Promise<Answer<T>> {
  try {
    const response = await fetch(url, { credentials: 'same-origin', ...options });
    return { body: await response.json().catch(() => null) as (T & Verdict) | null, isCut: false };
  } catch {
    return { body: null, isCut: true };
  }
}

/** 서버가 받아들이지 않은 까닭. 받아들였으면 빈 글이다. */
export function refusalOf({ body, isCut }: Answer<object>, cutText: string, otherText: string): string {
  if (isCut) return cutText;
  if (body?.success) return '';
  return reasonText(body?.error) || reasonText(body?.message) || otherText;
}
