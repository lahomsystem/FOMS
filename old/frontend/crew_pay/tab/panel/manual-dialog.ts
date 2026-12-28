/** 직접 넣은 줄을 지울지 묻는 창. */

import { add, make } from '../dom';
import { openDialog } from '../dialog';
import { reload } from '../load';
import { request } from '../server';
import type { RequestFailed } from '../server';
import type { Tab } from '../state';
import { toast } from '../toast';
import type { ManualLine } from '../line-types';
import type { Person } from '../types';
import { won } from '../words';
import { manualUrl } from './manual-draft';
import { dayText } from './manual-form';

/** 그사이 마감했거나 남이 먼저 고쳤으면 자료를 다시 받고, 까닭은 창에 보인다. */
async function drop(tab: Tab, id: number): Promise<void> {
  try {
    await request('POST', `${manualUrl(tab)}/${encodeURIComponent(id)}/void`, {});
  } catch (error) {
    if ((error as RequestFailed).status === 409) await reload(tab);
    throw error;
  }
  toast(tab.root, '직접 넣은 줄을 지웠습니다.');
}

export function askDrop(tab: Tab, person: Person, day: string, line: ManualLine & { id: number }): void {
  openDialog(tab, {
    title: '직접 넣은 줄 지우기',
    context: [{ bold: dayText(day), text: ` · #${line.order_id} · ${line.item_name}` }, `시공자 ${person.worker}`],
    okText: '지우기',
    build: (body) => { add(body, make('p', 's-ip-hint', `이 줄을 지우면 ${won(line.total)}원이 합계에서 빠집니다. 지울까요?`)); },
    onOk: () => drop(tab, line.id),
  });
}
