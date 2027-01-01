/** 공장이나 날짜 하나만 제작 완료하는 저장. 답을 못 받은 저장은 처리됐을 수도 있으므로, 답을 받을 때까지 같은 열쇠로 다시 보내 한 번만 처리되게 한다. */

import { reasonText } from '../../shell/api';
import { OFFLINE } from './write';

interface Answer {
  success?: boolean;
  error?: unknown;
  message?: string;
  code?: string;
  data?: { code?: string } | null;
}

const SLOW = '응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.';
const WAIT_MS = 20_000;

/** 아직 답을 받지 못한 저장(주소와 본문)의 열쇠. */
const unanswered = new Map<string, string>();

function newKey(): string {
  // randomUUID 는 크롬 92 · 사파리 15.4 부터 있다.
  if (typeof window.crypto?.randomUUID === 'function') return window.crypto.randomUUID();
  return `sheet-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

function keyOf(job: string): string {
  const key = unanswered.get(job) ?? newKey();
  unanswered.set(job, key);
  return key;
}

/**
 * 화면을 다시 받아야 하면 null, 저장하지 못했으면 까닭을 준다. 서버가 까닭을 적지 않았으면 빈 글이다.
 * 이미 다른 단계로 넘어간 주문이면 까닭을 알림으로 보이고 null 을 준다.
 */
export async function sendPlain(url: string, body: object): Promise<string | null> {
  const text = JSON.stringify(body);
  const job = `${url} ${text}`;
  const stop = new AbortController();
  const clock = window.setTimeout(() => { stop.abort(); }, WAIT_MS);
  try {
    const response = await fetch(url, {
      method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': keyOf(job) }, body: text, signal: stop.signal,
    });
    const answer = await response.json().catch(() => null) as Answer | null;
    if (!answer) return stop.signal.aborted ? SLOW : '';
    unanswered.delete(job);
    if (response.ok && answer.success === true) return null;
    const why = reasonText(answer.error) || answer.message || '';
    if ((answer.code ?? answer.data?.code) !== 'INVALID_STAGE') return why;
    window.alert(why);
    return null;
  } catch {
    return stop.signal.aborted ? SLOW : OFFLINE;
  } finally {
    window.clearTimeout(clock);
  }
}
