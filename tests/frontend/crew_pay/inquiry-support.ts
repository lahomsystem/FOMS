/** 내역 창의 문의 시험이 함께 쓰는 자료. 이름과 번호는 모두 지어낸 것이다. */

import { drawInquiries } from '../../../frontend/crew_pay/tab/panel/inquiry';
import type { Reply } from '../support/server';
import { monthOf } from './panel-support';
import type { Drawing, Setup } from './panel-support';
import { good } from './support';
import { INQUIRIES, day, person } from './table-support';

export const LIST = `GET ${INQUIRIES}`;
export const PUT = `PUT ${INQUIRIES}/1`;
export const ANSWER = '[data-inquiry="1"] textarea';
export const SEND = '[data-inquiry="1"] .s-ipq-btn--p';
export const GO = '[data-inquiry="1"] .s-ipq-btns button:nth-of-type(2)';
export const FIX = '[data-inquiry="1"] .s-ipq-btns button:last-of-type';

export const drawing: Drawing = {
  old: (functions, tab, who, panel, body) => { functions.inquiryPanel?.(tab, who, panel, body); },
  now: drawInquiries,
};

export function inquiry(id: number, extra: object = {}): object {
  return {
    id, month: '2026-11', worker_key: 'key-가람', worker_name: '가람', status: 'OPEN', created_at: `2026-12-16 14:0${id}`, reason_label: '자수가 달라요',
    message: `문의 ${id}`, line_ref: { day: '2026-11-05', order_id: 11, item_ref: 'a', item_name: '붙박이장' }, ...extra,
  };
}

export const listOf = (...inquiries: object[]): Reply => () => good({ inquiries: structuredClone(inquiries), waiting: [] });

const line = (order: number | null, ref: string, name: string, amount: number): object => ({
  order_id: order, item_ref: ref, item_name: name, amount, auto_amount: amount, customer_name: '손님한', units: 2,
  override_entry_id: null, override_mode: null,
});

export const WORKER = person('가람', {
  days: [
    day('2026-11-05', { lines: [line(11, 'a', '붙박이장', 100000), line(11, 'b', '신발장', 50000), line(12, 'c', '싱크대', 70000)] }),
    day('2026-11-06', { lines: [line(13, 'd', '화장대', 40000)] }),
  ],
});

const row = (order: number, name: string, date = ''): string =>
  `<tr class="s-ipp-row${date ? ' is-dstart' : ''}">${date ? `<td class="s-ipp-date"><b>${date}</b></td>` : ''}<td><a href="/edit/${order}?open=erp-order">${name}</a></td><td>2자</td></tr>`;

/** 내역 표. 하루의 첫 줄에만 날짜 칸이 있다. */
export const TABLE = `<table class="s-ipp-det"><thead><tr><th>날짜</th></tr></thead><tbody>${[
  row(11, '붙박이장', '11/05'), row(11, '신발장'), row(12, '싱크대'), row(13, '화장대', '11/06'),
].join('')}</tbody></table>`;

export const setupOf = (inquiries: object[], setup: Partial<Setup> = {}) => (): Setup => ({
  data: monthOf(WORKER), body: TABLE, ...setup, replies: { [LIST]: listOf(...inquiries), ...setup.replies },
});
