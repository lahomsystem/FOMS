/** 획 요약을 모으는 동안에만, 모은 것을 서버 기록으로 보낸다. */
import { csrfHeader } from './pen-send';
import * as touch from './touch';

const EVERY_MS = 2000;

type Send = (url: string, options: RequestInit) => Promise<unknown>;

/** 살펴보려고 보내는 것이라 실패해도 그냥 버린다. */
async function report(): Promise<void> {
  const body = touch.drain();
  if (!body.strokes.length) return;
  const call = (window as Window & { fomsMutationFetch?: Send }).fomsMutationFetch ?? fetch;
  const headers = { 'Content-Type': 'application/json', Accept: 'application/json', ...csrfHeader() };
  try {
    await call('/api/production/pen-log', { method: 'POST', credentials: 'same-origin', headers, body: JSON.stringify(body) });
  } catch { /* 다음 획부터 다시 보낸다. */ }
}

export function startLog(): void {
  if (touch.LOG) setInterval(() => { void report(); }, EVERY_MS); // perf-ok: 문서마다 한 번만 부른다
}
