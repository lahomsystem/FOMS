/** 시공비 고치기 창: 품목 줄, 운임, 채움의 금액을 까닭과 함께 바꾸거나 자동 계산으로 되돌린다. */

import { openDialog } from '../dialog';
import type { ContextLine } from '../dialog';
import { make } from '../dom';
import { request } from '../server';
import type { Tab } from '../state';
import type { DayLine } from '../line-types';
import type { Day, Person } from '../types';
import { dayMinText, shortDay, units, weekday } from '../words';
import { FixForm } from './fix-form';
import type { Fix } from './fix-form';

const TITLES: Readonly<Record<Fix['target'], string>> = {
  ITEM: '시공비 직접 고치기', FREIGHT: '운임 직접 고치기', FILL: '5자 채움 직접 고치기',
};

function contextOf({ line, day, person }: Fix): ContextLine[] {
  const bold = `${shortDay(day)}(${weekday(day)})`;
  if (!line) return [{ bold, text: '' }, `시공자 ${person.worker} · 이 금액은 그날 하루에 한 번 붙습니다`];
  const parts = [`주문 #${line.order_id}`, line.customer_name, line.item_name || '품목'].filter(Boolean);
  return [{ bold, text: ` · ${parts.join(' · ')}` }, `시공자 ${person.worker}`];
}

/** 품목이 나중에 바뀌면 서버가 알아챌 수 있게 지금의 이름과 자수도 함께 보낸다. */
function itemValues({ order_id, item_ref, item_name, item_units }: DayLine): object {
  return { order_id, item_ref, snapshot: { item_name, item_units } };
}

function payloadOf(fix: Fix, form: FixForm): object {
  const together = form.together();
  return {
    kind: 'OVERRIDE',
    work_date: fix.day,
    worker_name: fix.person.worker,
    override_target: fix.target,
    override_mode: form.mode(),
    auto_amount: fix.auto,
    reason: form.reason,
    ...(fix.entryId ? { replaces: fix.entryId } : {}),
    ...(together ? { together } : {}),
    ...(fix.line ? itemValues(fix.line) : {}),
    ...form.amountValues(),
  };
}

export function openFix(tab: Tab, fix: Fix): void {
  const form = new FixForm(fix);
  openDialog(tab, {
    title: TITLES[fix.target],
    context: contextOf(fix),
    okText: '저장',
    altText: fix.entryId ? '자동으로 되돌리기' : '',
    build: (body) => form.draw(body),
    // 저장하는 동안에는 check 를 부르지 않으므로, 그때 고친 칸도 미리 보기에 나오게 따로 부른다.
    onInput: () => { form.refresh(); },
    check: () => form.refresh(),
    onOk: () => request('POST', tab.urls.entries, payloadOf(fix, form)),
    onAlt: () => {
      if (!form.reason) throw new Error('되돌리는 까닭을 적어 주세요.');
      return request('POST', `${tab.urls.entries}/${fix.entryId}/void`, { reason: form.reason });
    },
  });
}

function fixButton(text: string, open: () => void): HTMLButtonElement {
  const button = make('button', 's-ops-btn s-ops-btn--xs', text);
  button.type = 'button';
  button.addEventListener('click', open);
  return button;
}

/** 품목 줄의 [고치기]. */
export function lineFixButton(tab: Tab, person: Person, day: string, line: DayLine): HTMLButtonElement {
  const { auto_amount: auto, amount: current, override_entry_id: entryId, override_mode: mode } = line;
  return fixButton('고치기', () => openFix(tab, { target: 'ITEM', person, day, line, auto, current, entryId, mode }));
}

function freightFix(person: Person, { day, far_km, freight, freight_auto, freight_entry_id }: Day): Fix {
  const far = far_km === null || far_km === undefined ? '' : `가장 먼 현장 ${far_km}km → `;
  return { target: 'FREIGHT', person, day, auto: freight_auto, current: freight, entryId: freight_entry_id, autoNote: `${far}운임표대로 =` };
}

function fillFix(person: Person, day: Day): Fix {
  const autoNote = `그날 ${units(day.units)}자 → ${dayMinText(day)}까지 채움 =`;
  return { target: 'FILL', person, day: day.day, auto: day.fill_auto, current: day.fill, entryId: day.fill_entry_id, autoNote };
}

/** 하루의 [운임 고치기] · [채움 고치기]. */
export function dayFixButton(tab: Tab, person: Person, day: Day, target: 'FREIGHT' | 'FILL'): HTMLButtonElement {
  if (target === 'FREIGHT') return fixButton('운임 고치기', () => openFix(tab, freightFix(person, day)));
  return fixButton('채움 고치기', () => openFix(tab, fillFix(person, day)));
}
