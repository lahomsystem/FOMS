/** 직접 넣는 줄 시험이 함께 쓰는 자료. 이름과 주소는 모두 지어낸 것이다. */

import { drawManualLines } from '../../../frontend/crew_pay/tab/panel/manual';
import type { Reply } from '../support/server';
import { monthOf } from './panel-support';
import type { Drawing, Screen, Setup } from './panel-support';
import { good } from './support';
import { day, person } from './table-support';

export const LINES = '/api/installer-pay/manual-lines';
export const NEW = '.s-ipm-form.is-new';
export const EDIT = '.s-ipm-form:not(.is-new)';
export const SAVE_NEW = `${NEW} .s-ipa-btn--p`;
export const SAVE_EDIT = `${EDIT} .s-ipa-btn--p`;
export const CANCEL = `${EDIT} .s-ipm-act .s-ipa-btn:not(.s-ipa-btn--p)`;
export const EDIT_BUTTON = '.s-ipm-btns button:first-child';
export const DROP_BUTTON = '.s-ipm-btns button:last-child';
export const box = (name: string, row = NEW): string => `${row} [data-ipm="${name}"]`;

export const drawing: Drawing = {
  old: (functions, tab, who, panel, body) => { functions.manualPanel?.(tab, who, panel, body); },
  now: drawManualLines,
};

export const LINE = {
  id: 31, order_id: 1201, item_name: '붙박이장', units: 2.5, work: 150000, freight: 10000, total: 160000,
  customer_name: '손님한', address: '가상시 나무로 1', record: { created_by: '김회계', created_at: '2026-12-01 10:20', reason: '옛 기록' },
};
export const OTHER = { id: 32, order_id: 1300, item_name: '', units: 0, work: 0, freight: 0, total: -1000, customer_name: null, address: '' };

export const withLines = (extra: object = {}): object =>
  monthOf(person('가람', { days: [day('2026-11-05', { manuals: [LINE, OTHER] }), day('2026-11-09'), day('2026-11-20', { manuals: undefined })] }), extra);
export const withoutLines = (extra: object = {}): object => monthOf(person('가람'), extra);

const replies = (): Record<string, Reply> => ({
  [`GET ${LINES}/order/1201`]: () => good({ customer_name: '손님한', address: '가상시 나무로 1' }),
  [`GET ${LINES}/order/1300`]: () => good({ customer_name: '', address: null }),
  [`GET ${LINES}/order/1400`]: () => good(null),
  [`POST ${LINES}`]: () => good({ id: 40 }),
});

export const setupOf = (data: () => object, more: Partial<Setup> = {}) => (): Setup =>
  ({ data: data(), ...more, replies: { ...replies(), ...more.replies } });

export type Values = Partial<Record<'date' | 'order' | 'item' | 'units' | 'work' | 'freight', string>>;
export const FULL: Values = { date: '2026-11-07', order: '1201', item: '붙박이장', units: '2.5', work: '150000', freight: '10000' };

export function fill({ type }: Screen, values: Values, row = NEW): void {
  for (const [name, value] of Object.entries(values)) type(box(name, row), value);
}
