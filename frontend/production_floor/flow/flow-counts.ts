/** 위 탭의 '내 공정'과 '작업 중' 숫자. */

import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { get, pageUrl } from './flow-get';

interface CountsBody {
  success?: boolean;
  data?: { counts?: Record<string, unknown> | null } | null;
}

const counterOf = (key: string): HTMLElement | null => root.querySelector(`[data-flow-count="${key}"]`);

const keyOf = (counter: Element): string => attr(counter, 'data-flow-count');

function setCount(key: string, count: unknown): void {
  const counter = counterOf(key);
  if (!counter || typeof count !== 'number' || count < 0) return;
  counter.textContent = String(count);
  counter.hidden = false;
}

export function addOne(key: string): void {
  const counter = counterOf(key);
  if (counter && !counter.hidden) setCount(key, Math.max(0, Number(counter.textContent || 0) + 1));
}

/** 다시 받은 화면에 적힌 숫자를 옮겨 적는다. */
export function copyCounts(page: ParentNode): void {
  page.querySelectorAll<HTMLElement>('[data-flow-count]').forEach((counter) => {
    if (!counter.hidden) setCount(keyOf(counter), Number(counter.textContent));
  });
}

/** 서버가 비워 둔 숫자를 받아 채운다. `all` 이면 보이는 숫자도 다시 받는다. 못 받으면 그대로 둔다. */
export async function receiveCounts(all: boolean): Promise<void> {
  const keys = [...root.querySelectorAll<HTMLElement>('[data-flow-count]')].filter((counter) => all || counter.hidden).map(keyOf);
  if (!keys.length) return;
  const response = await get(pageUrl({ view: 'counts' }), 'application/json');
  try {
    const body = response?.ok ? (await response.json()) as CountsBody | null : null;
    const counts = body?.success === true ? body.data?.counts : null;
    if (counts && root.isConnected) keys.forEach((key) => setCount(key, counts[key]));
  } catch {
    // 숫자만 옛것으로 남는다.
  }
}
