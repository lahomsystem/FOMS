/** 위 탭의 '남은 공정'과 '바뀐 것' 숫자를 다시 받아 적는다. */

import { root } from '../lib/home';

const COUNTS_URL = '/erp/production/home?view=counts';

interface CountsBody {
  success?: boolean;
  data?: { counts?: { making?: unknown; changed?: unknown } | null } | null;
}

export const tabLinks = (): HTMLAnchorElement[] => [...root.querySelectorAll<HTMLAnchorElement>('.foms-prod-home__navtab[href]')];

export function tabOf(link: HTMLAnchorElement): string {
  try {
    return new URL(link.href, window.location.origin).searchParams.get('tab') || 'date';
  } catch {
    return '';
  }
}

/** `hot` 이면 숫자가 있을 때 빨간 점을 단다. */
function setCount(tab: string, count: unknown, hot: boolean): void {
  if (typeof count !== 'number') return;
  for (const link of tabLinks()) {
    const small = tabOf(link) === tab ? link.querySelector('small') : null;
    if (!small) continue;
    small.textContent = String(count);
    if (hot) small.classList.toggle('is-hot', count > 0);
  }
}

/** 못 받으면 숫자를 그대로 둔다. 다음에 화면을 받으면 맞는다. */
export async function receiveCounts(): Promise<void> {
  try {
    const response = await fetch(COUNTS_URL, { method: 'GET', credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } });
    const body = response.ok ? (await response.json()) as CountsBody | null : null;
    const counts = body?.success === true ? body.data?.counts : null;
    if (!counts || !root.isConnected) return;
    setCount('steps', counts.making, false);
    setCount('changes', counts.changed, true);
  } catch {
    // 숫자만 옛것으로 남는다.
  }
}
