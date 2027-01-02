/** 내역 창 시험이 함께 쓰는 자료. 갖가지 줄이 모두 든 사람 하나와 앞뒤로 넘겨 볼 두 사람이 있다. 이름은 모두 지어낸 것이다. */

import { expect, onTestFinished } from 'vitest';
import { need, press, settled } from '../support/screen';
import type { Reply } from '../support/server';
import { good, openNew, openOld, outcomeOf } from './support';
import type { Opened, Setup } from './support';
import { INQUIRIES, day, monthReply } from './table-support';

export const SETTINGS_API = '/api/installer-pay/settings';
export const ENTRIES_API = '/api/installer-pay/entries';
export const PANEL = '[data-settlement-ip-panel]';
export const DIALOG = '[data-settlement-ip-dbackdrop]';

const record = { reason: '현장 확인', created_by: '이영희', created_at: '2026-11-20 10:20' };
export const line = (extra: object = {}): object => ({
  order_id: 31, item_ref: 'a', item_name: '붙박이장', customer_name: '가나 손님', address: '경기 수원시 지어낸로 1', category: '붙박이',
  item_units: '3.5', share: '3.5', units: '3.5', unit_price: 30000, amount: 105000, auto_amount: 105000, checks: [], total: 105000, co_workers: [], ...extra,
});

const BUSY_DAY = day('2026-11-05', {
  units: '4.5', units_filled: 5, fill: 15000, fill_auto: 15000, fill_entry_id: 71, freight: 0, freight_auto: 0, far_km: 42.5, total: 420000,
  sites: [31, { order_id: 31 }], lines: [
    line({ done: true, regional: true, with_outsource: true, name_split: true, checks: ['단가 확인'], co_workers: [{ worker: '김철수', worker_key: 'key-김철수' }], units: '1.75', share: '1.75' }),
    line({ item_ref: 'b', item_name: '신발장', overridden: true, override_entry_id: 72, override_mode: 'AMOUNT', override_record: record, auto_amount: 90000, remake_half: true }),
    line({ order_id: 32, item_ref: 'c', item_name: '화장대', customer_name: '', address: null, workers_picked: true, worker_pick_entry_id: 73, worker_pick_record: record,
      category_picked: true, category_pick_entry_id: 74, category_pick_record: record, price_label: '1식', unit_price: null, amount: null }),
  ],
  pending: [{ order_id: 33, item_ref: 'd', item_name: '드레스룸', customer_name: '다라 손님', address: '경기 수원시 지어낸로 3' }],
  as_lines: [
    { order_id: 34, cycle_id: 'as-1', customer_name: '마바 손님', address: '경기 수원시 지어낸로 4', billing: 'PAID', customer_amount: 50000, amount: 30000, confirmed: true, worker: '홍길동', slot_worker: '홍길동', entry_id: 75, checks: [], record, total: 30000 },
    { order_id: 35, cycle_id: 'as-2', customer_name: '사아 손님', address: '', billing: null, amount: null, confirmed: false, worker: '홍길동', checks: ['무상인지 확인'] },
  ],
  remake_lines: [{ order_id: 31, cycle_id: 're-1', day: '2026-11-05', worker: '홍길동', payer: '홍길동', amount: 40000, decided: true, reason: '치수 틀림', first_day: '2026-11-05', first_workers: ['홍길동'], refs: ['a'], items: ['붙박이장'], customer_name: '가나 손님', address: '경기 수원시 지어낸로 1' },
    { order_id: 32, cycle_id: 're-2', day: '2026-11-05', worker: '홍길동', payer: '', amount: null, decided: false, reason: '문짝 긁힘', first_day: '2026-10-02', first_workers: ['김철수'], refs: ['c'], items: ['화장대'], customer_name: '', address: '' }],
  manuals: [{ id: 81, order_id: 36, item_name: '선반', customer_name: '자차 손님', units: 2, work: 50000, freight: 10000, total: 60000, record }],
  extras: [
    { label: '사다리차', qty: 1, amount: 30000, order_id: 31, item_ref: 'a', reason: '골목이 좁음', entry_id: 76 },
    { label: '철거', qty: '1.5', amount: 15000, order_id: 32, item_ref: null, entry_id: 77 },
    { label: '식대', qty: 1, amount: 9000, order_id: null, item_ref: null, entry_id: null },
  ], extras_total: 54000,
});
const FIXED_DAY = day('2026-11-08', {
  units: 5, fill: 20000, fill_auto: 10000, fill_overridden: true, fill_entry_id: 78, fill_override_record: record, sites: [37, 38], far_km: 101,
  freight: 50000, freight_auto: null, freight_overridden: true, freight_entry_id: 79, freight_override_record: record,
  freight_with: [{ worker: '라마바', override_entry_id: 9 }],
  lines: [line({ order_id: 37 }), line({ order_id: 38, address: '인천 연수구 지어낸로 9', item_units: null, checks: undefined, first_pay: true })],
});
const HELD_DAY = day('2026-11-09', { fill_held: '단가가 비었습니다.', freight_held: true, freight: null, freight_region: '제주', lines: [line({ order_id: 39, unit_price: null, amount: null })] });

/** 모든 줄이 하나씩은 든 사람. */
export const busy = (extra: object = {}): object => ({
  worker: '홍길동', worker_key: 'key-홍길동', tax_type: 'WITHHOLD_3_3', tax: { income: 12000, local: 1200 }, construction: 300000, freight: 60000, extras: 54000,
  adjustment: -5000, total: 409000, pay: 395800, pay_after_advance: 295800, units_filled: 15, checks: ['단가가 빈 줄이 있습니다', '운임을 정해 주세요'], checked: false, can_check: true, paid: false,
  adjustments: [{ source_month: '2026-10', kind: 'item', day: '2026-10-07', order_id: 31, item_ref: 'a', item_name: '지난달 장식장', before: 20000, after: 15000, amount: -5000 }],
  advances: [{ id: 92, date: '2026-11-08', amount: 100000, memo: '먼저 드림' }],
  cleared: [
    { day: '2026-11-08', customer_name: '', item_name: '', workers: [], entry_id: 0 },
    { day: '2026-11-01', customer_name: '카타 손님', item_name: '협탁', workers: ['홍길동', '김철수'], record, entry_id: 93 },
    { day: '2026-11-30', customer_name: '파하 손님', item_name: '책장', workers: ['홍길동'], entry_id: 94 },
  ],
  days: [BUSY_DAY, FIXED_DAY, HELD_DAY, day('2026-11-10')], ...extra,
});
export const plain = (worker: string, extra: object = {}): object => busy({
  worker, worker_key: `key-${worker}`, tax_type: 'VAT_10', tax: { vat: 40900 }, adjustment: 0, checks: [], adjustments: [], advances: [], cleared: [],
  days: [day('2026-11-03', { lines: [line({ order_id: 41, co_workers: [{ worker: '홍길동', worker_key: 'key-홍길동' }] })] })], ...extra,
});

export const INQUIRY = { id: 95, status: 'OPEN', month: '2026-11', worker_key: 'key-홍길동', worker_name: '홍길동', line_ref: { day: '2026-11-05', order_id: 31, item_ref: 'a', item_name: '붙박이장' }, reason_label: '자수', message: '자수가 다른 것 같습니다', created_at: '2026-11-21 08:00' };
const PRICES = [{ effective_date: '2026-01-01', freight: { free_km: 60 } }, { effective_date: '2026-11-06', freight: { free_km: 90 } }];
export const settings = (): object => ({ version: 3, settings: { workers: [{ name: '홍길동' }, { name: '김철수' }, { name: '이영희' }], price_versions: PRICES }, workers: [{ name: '홍길동' }, { name: '김철수' }, { name: '이영희' }], price_versions: PRICES });

export const PEOPLE = (): object[] => [busy(), plain('김철수'), plain('이영희', { tax_type: null, tax: null, pay: null, days: undefined })];
export const replies = (month: object = {}, more: Record<string, Reply> = {}): Record<string, Reply> => ({
  ...monthReply({ people: PEOPLE(), ...month }),
  [`GET ${INQUIRIES}`]: () => good({ inquiries: [INQUIRY], waiting: [INQUIRY] }),
  [`GET ${SETTINGS_API}`]: () => good(settings()),
  [`POST ${ENTRIES_API}`]: () => good({}),
  ...more,
});

/** 시험용 화면의 tbody 에는 줄 목록이 없어 채워 준다. */
export function giveRows(): void {
  const kind = Object.getPrototypeOf(document.createElement('tbody')) as object;
  if ('rows' in kind) return;
  Object.defineProperty(kind, 'rows', {
    configurable: true,
    get(this: HTMLElement) { return this.tagName === 'TBODY' ? this.querySelectorAll('tr') : undefined; },
  });
  onTestFinished(() => { Reflect.deleteProperty(kind, 'rows'); });
}

export const openPerson = ({ root }: Opened, worker = '홍길동'): Promise<void> => press(root, `tr[data-settlement-ip-row="key-${worker}"]`);

/** 글이 똑같은 단추를 누른다. */
export async function pressText(root: ParentNode, text: string, at = 0): Promise<void> {
  const found = Array.from(root.querySelectorAll('button')).filter((button) => button.textContent === text)[at];
  if (!found) throw new Error(`화면에 '${text}' 단추가 없습니다.`);
  found.setAttribute('data-pressed-here', '1');
  await press(root, '[data-pressed-here]');
  found.removeAttribute('data-pressed-here');
}

/** 속성을 적은 차례는 견주지 않는다. 다른 곳을 찾기 쉽게 태그마다 줄을 바꾼다. */
function tidy(html: string): string {
  const box = document.createElement('div');
  box.innerHTML = html;
  for (const node of box.querySelectorAll('*')) {
    const attributes = Array.from(node.attributes, ({ name, value }): [string, string] => [name, value]).sort(([one], [other]) => (one < other ? -1 : 1));
    for (const [name] of attributes) node.removeAttribute(name);
    for (const [name, value] of attributes) if (name !== 'class' || value) node.setAttribute(name, value);
  }
  return box.innerHTML.replace(/></g, '>\n<');
}

/** 창의 지금 모습. */
export const panelNow = ({ root }: Opened): string => tidy(need(root, PANEL).outerHTML);

type Outcome = { html: string[]; requests: { method: string; path: string; body: unknown }[] };
export type Same = Outcome & { seen: unknown };

/** 옛것과 새것을 차례로 열어 같은 일을 시키고 화면 · 요청 · 본 것을 견준다. */
export async function expectSame(setupOf: () => Setup, act: (opened: Opened) => unknown = () => undefined): Promise<Same> {
  giveRows();
  const results: Same[] = [];
  for (const open of [openOld, openNew]) {
    const opened = await open(setupOf());
    const seen = await act(opened);
    await settled();
    const outcome = outcomeOf(opened) as Outcome;
    results.push({ html: tidy(outcome.html.join('\n')).split('\n'), requests: outcome.requests, seen });
    opened.shell.remove();
    document.dispatchEvent(new Event('foms:main-content-swapped'));
  }
  expect(results[1]).toEqual(results[0]);
  return results[1] as Same;
}
