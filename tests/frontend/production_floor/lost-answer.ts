/** 서버가 처리했는지 모르는 채 답을 받지 못하는 장면. */
import { vi } from 'vitest';
import { type Log, plain } from './browser';
import type { Seen } from './home-screen';

export const LOST = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
export const SLOW = '응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.';

/** 첫 저장은 끊을 때까지 답이 오지 않는다. 그다음부터는 적어 둔 답이 온다. */
export function hangOnce(log: Log): void {
  const next = window.fetch;
  let waiting = true;
  vi.stubGlobal('fetch', (url: string, init: RequestInit) => {
    if (!waiting) return next(url, init);
    waiting = false;
    log.push(['fetch', url, plain(init)]);
    return new Promise((_resolve, reject) => {
      init.signal?.addEventListener('abort', () => { reject(new DOMException('aborted', 'AbortError')); });
    });
  });
}

/** 보낸 저장마다 붙인 열쇠. */
export const keysOf = (seen: Seen): unknown[] => seen.log.filter(([kind]) => kind === 'fetch').map(([, , init]) => (
  (init as { headers: Record<string, string> }).headers['Idempotency-Key']));
export const alertsOf = (seen: Seen): unknown[] => seen.log.filter(([kind]) => kind === 'alert').map(([, text]) => text);
export const reloadsOf = (seen: Seen): number => seen.log.filter(([kind]) => kind === 'reload').length;
