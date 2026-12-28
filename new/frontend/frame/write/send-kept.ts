/** 넣어 둔 저장 하나를 서버에 보내기. */

import { device } from './device';
import type { SavedWrite } from './device-types';

const SEND_TIMEOUT_MS = 15 * 1000;

/** `sent` 받았다 · `conflict` 다른 내용이 있다 · `refused` 받지 않았다 · `stop` 받았는지 몰라 남기고 멈춘다. */
export type Answer =
  | { kind: 'sent'; unchanged: boolean; updatedAt?: string }
  | { kind: 'conflict' | 'refused' | 'stop' };

/** 로그인이 풀렸거나 서버가 바쁘면 나중에 다시 보내야 한다. */
function shouldTryLater({ redirected, status }: Response): boolean {
  return redirected || [401, 403, 408, 429].includes(status) || status >= 500;
}

async function readAnswer(response: Response): Promise<Answer> {
  if (shouldTryLater(response)) return { kind: 'stop' };
  if (!response.ok) return { kind: response.status === 409 ? 'conflict' : 'refused' };
  const body = await response.json();
  if (!body || body.success === false) return { kind: 'refused' };
  return { kind: 'sent', unchanged: body.unchanged === true, updatedAt: body.updated_at };
}

async function send(saved: SavedWrite, body: string | null | undefined, ifMatch: string | undefined, deadline: number): Promise<Answer> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), Math.min(SEND_TIMEOUT_MS, deadline - Date.now()));
  const headers: Record<string, string> = { 'content-type': 'application/json', ...device.plainHeaders(saved.headers) };
  if (ifMatch) headers['x-if-match'] = ifMatch;
  headers['x-foms-late'] = '1';
  try {
    return await readAnswer(await fetch(saved.url, {
      method: saved.method || 'PUT', headers, body: body || null, credentials: 'same-origin', signal: controller.signal,
    }));
  } catch {
    return { kind: 'stop' };
  } finally {
    clearTimeout(timer);
  }
}

/**
 * 답을 못 받은 앞 본문이 있으면 그것부터 다시 보내고 마지막에 지금 본문을 보낸다.
 * 서버가 앞 본문을 이미 갖고 있으면 새 표식을 받으므로, 내가 쓴 글끼리 충돌하지 않는다.
 */
export async function sendInOrder(saved: SavedWrite, deadline: number): Promise<Answer> {
  let ifMatch: string | undefined;
  for (const body of (saved.earlier ?? []).filter((earlier) => earlier !== saved.body)) {
    const answer = await send(saved, body, ifMatch, deadline);
    if (answer.kind === 'stop') return answer;
    if (answer.kind === 'sent' && answer.updatedAt) ifMatch = answer.updatedAt;
  }
  return send(saved, saved.body, ifMatch, deadline);
}
