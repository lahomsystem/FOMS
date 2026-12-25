/** 사람별 표 · 숫자 칸 · 마감 시험이 함께 쓰는 자료와 견주는 도우미. 이름은 모두 지어낸 것이다. */

import { expect } from 'vitest';
import { settled } from '../support/screen';
import type { Reply } from '../support/server';
import { MONTH_API, YEAR_API, good, monthData, openNew, openOld, outcomeOf } from './support';
import type { Opened, Setup } from './support';

export const CHECKS = '/api/installer-pay/checks';
export const CLOSINGS = '/api/installer-pay/closings';
export const STATEMENTS = '/api/installer-pay/statements';
export const INQUIRIES = '/api/installer-pay/inquiries';

type Act = (opened: Opened) => Promise<unknown> | void;
export interface Same {
  html: string[];
  requests: { method: string; path: string; body: unknown }[];
  seen: unknown;
}

/** 옛것과 새것을 차례로 열어 같은 일을 시키고 화면 · 요청 · 본 것을 견준다. 답은 열 때마다 새로 만든다. */
export async function expectSame(setupOf: () => Setup, act: Act = () => undefined): Promise<Same> {
  const results: object[] = [];
  for (const open of [openOld, openNew]) {
    const opened = await open(setupOf());
    const seen = await act(opened);
    await settled();
    results.push({ ...outcomeOf(opened), seen });
    opened.shell.remove();
    document.dispatchEvent(new Event('foms:main-content-swapped'));
  }
  expect(results[1]).toEqual(results[0]);
  return results[1] as Same;
}

export const monthReply = (extra: object): Record<string, Reply> => ({ [`GET ${MONTH_API}`]: () => good(monthData(extra)) });
export const yearReply = (data: unknown): Record<string, Reply> => ({ [`GET ${YEAR_API}`]: () => good(data) });

export function day(date: string, extra: object = {}): object {
  return {
    day: date, units: 4, units_filled: 5, min_units: 5, freight: 20000, extras_total: 0, total: 320000,
    sites: [], extras: [], lines: [], as_lines: [], remake_lines: [], manuals: [], ...extra,
  };
}

export function person(worker: string, extra: object = {}): object {
  return {
    worker, worker_key: `key-${worker}`, construction: 300000, extras: 0, freight: 20000, adjustment: 0, total: 320000,
    tax_type: 'WITHHOLD_3_3', tax: { tax_income: 9600, tax_local: 960, vat: 0 }, pay: 309440, pay_after_advance: null,
    units_filled: 5, checks: [], adjustments: [], checked: false, can_check: true, paid: false, status: null,
    fingerprint: `print-${worker}`, days: [day('2026-11-05')], ...extra,
  };
}

/** 지급 방식과 값의 모양이 저마다 다른 사람들. */
export const PEOPLE = [
  person('하늘', { checked: true, total: 1234567.6, extras: -5000, adjustment: -12000, adjustments: [{}, {}] }),
  person('가람', { tax: null, pay: null, checks: ['주소 없음', '자수 없음'], can_check: false, extras: null }),
  person('나루', { check_stale: true, checked: false, fingerprint: null, pay_after_advance: -3000 }),
  person('바다', {
    tax_type: 'VAT_10', tax: { vat: 32000 }, pay: 352000, checked: true, check_stale: true, units_filled: 12.34,
    days: [
      day('2026-11-05', { units_filled: null, units: 7.25, manuals: [{ units: 1, freight: 5000, customer_name: '손님한' }, { freight: 'x' }], total: 400000 }),
      day('2026-11-06', { min_units: 7, extras_total: -3000, total: null, lines: [{ customer_name: '손님두' }] }),
    ],
  }),
  person('산들', { tax_type: 'VAT_10', tax: { vat: 0 } }),
  person('노을', { tax_type: 'NONE', tax: {}, total: 0, construction: 0, freight: 0, pay: 0, units_filled: 0, days: [] }),
  person('구름', { tax_type: 'ODD', tax: null, pay: null, units_filled: null, days: [day('2026-11-07', { as_lines: [{ customer_name: null }] })] }),
  person('별빛', { tax_type: null, days: undefined, units_filled: undefined, total: 'x', construction: '1000.5' }),
];

export const SUMMARY = {
  people: 8, total: 7777777, construction: 6000001, freight: 111, extras: -222, adjustment: 333, units_filled: 77.77,
  pay: 5555555, pay_after_advance: 5555554, checks: 1234,
  groups: { WITHHOLD_3_3: { total: 1, construction: 2, freight: 3, extras: null, adjustment: 4, units_filled: null, pay: 5, tax: 6, vat: 0 } },
};

/** 표 줄마다의 글. */
export function rowTexts(root: HTMLElement): string[] {
  return Array.from(root.querySelectorAll('[data-settlement-ip-grid] tr'), (row) =>
    Array.from(row.children, (cell) => cell.textContent).join('|'));
}
