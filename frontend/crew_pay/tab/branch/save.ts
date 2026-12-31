/** 지사 금액을 고친 것을 서버에 보낸다. */

import { reload } from '../load';
import { request } from '../server';
import type { RequestFailed } from '../server';
import type { Tab } from '../state';
import { toast } from '../toast';
import { branchUrl } from './server';

/** 그사이 마감했거나 남이 먼저 고쳤으면 자료를 다시 받고, 까닭은 창에 보인다. */
export async function send(tab: Tab, path: string, payload: object, done: string): Promise<void> {
  try {
    await request('POST', branchUrl(path), payload);
  } catch (error) {
    if ((error as RequestFailed).status === 409) await reload(tab);
    throw error;
  }
  toast(tab.root, done);
}

/** 고친 기록을 무효로 돌린다. */
export function undo(tab: Tab, entryId: number | null | undefined, done: string): Promise<void> {
  return send(tab, `/entries/${encodeURIComponent(String(entryId))}/void`, {}, done);
}
