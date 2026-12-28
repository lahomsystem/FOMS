/** 직접 넣거나 정한 값을 까닭을 받고 없던 일로 하는 창. */

import { askReason } from '../dialog';
import type { ContextLine } from '../dialog';
import { request } from '../server';
import type { Tab } from '../state';

interface UndoOptions {
  title: string;
  context: readonly ContextLine[];
  okText: string;
  hint?: string;
}

export function askToUndo(tab: Tab, entryId: number, options: UndoOptions): void {
  askReason(tab, { ...options, run: (reason) => request('POST', `${tab.urls.entries}/${entryId}/void`, { reason }) });
}
