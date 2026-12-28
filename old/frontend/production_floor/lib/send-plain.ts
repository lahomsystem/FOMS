/** 공장이나 날짜 하나만 제작 완료하는 저장. 공용 저장 함수는 답이 늦으면 스스로 끊으므로 쓰지 않고, 답이 올 때까지 기다린다. */

import { reasonText } from '../../shell/api';
import { OFFLINE } from './write';

interface Answer {
  success?: boolean;
  error?: unknown;
  message?: string;
}

/** 저장했으면 null, 못 했으면 까닭을 준다. 서버가 까닭을 적지 않았으면 빈 글이다. */
export async function sendPlain(url: string, body: object): Promise<string | null> {
  try {
    const response = await fetch(url, {
      method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    const answer = await response.json().catch(() => null) as Answer | null;
    if (response.ok && answer?.success === true) return null;
    return reasonText(answer?.error) || answer?.message || '';
  } catch {
    return OFFLINE;
  }
}
