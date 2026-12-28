/** 추가 금액 창: 한 사람의 하루에 더 드릴 돈을 넣는다. */

import { openDialog } from '../dialog';
import type { ContextLine } from '../dialog';
import { reload } from '../load';
import { RequestFailed, request } from '../server';
import type { Tab } from '../state';
import type { Person } from '../types';
import { shortDay, weekday } from '../words';
import { loadCatalog } from './catalog';
import type { Catalog } from './catalog';
import { ExtraForm } from './extra-form';
import type { ExtraTarget } from './extra-form';
import type { ExtraLine } from './types';

/** 이미 넣은 것. 품목 줄에서 열었으면 그 줄에 붙은 것만 준다. */
function savedExtras({ days = [] }: Person, day: string, { order_id, item_ref }: ExtraTarget): ExtraLine[] {
  const extras = days.find((each) => each.day === day)?.extras ?? [];
  if (!order_id) return extras;
  return extras.filter((line) => line.order_id === order_id && (!item_ref || !line.item_ref || line.item_ref === item_ref));
}

export function contextOf({ worker }: Person, day: string, { order_id, customer_name, item_name }: ExtraTarget): ContextLine[] {
  const line = order_id ? ` · ${[`#${order_id}`, customer_name, item_name].filter(Boolean).join(' · ')}` : '';
  return [{ bold: `${shortDay(day)}(${weekday(day)})`, text: line }, `시공자 ${worker}`];
}

/** 같은 값이 막 들어갔으면 서버가 409 로 막는다. 그때는 화면을 새로 읽어 이미 넣은 것을 보여 준다. */
async function send(tab: Tab, payload: object): Promise<void> {
  try {
    await request('POST', tab.urls.entries, payload);
  } catch (error) {
    if (!(error instanceof RequestFailed) || error.status !== 409) throw error;
    await reload(tab);
    throw new Error('이미 넣었습니다. 화면을 새로 읽었습니다.');
  }
}

/** `target` 을 주면 그 주문과 품목에 붙인다. */
export async function openExtra(tab: Tab, person: Person, day: string, target: ExtraTarget = {}): Promise<void> {
  // 설정을 못 읽어도 금액을 직접 적어 넣을 수 있다.
  const { extras } = await loadCatalog(tab, day).catch((): Catalog => ({ extras: [], as_items: [] }));
  const form = new ExtraForm(extras, target, person.worker);
  openDialog(tab, {
    title: '추가 금액 넣기',
    context: contextOf(person, day, target),
    okText: '추가 금액 넣기',
    build: (body) => form.draw(body, savedExtras(person, day, target)),
    onInput: () => form.refresh(),
    onOk: () => send(tab, { kind: 'EXTRA', work_date: day, worker_name: person.worker, ...form.values() }),
  });
}
