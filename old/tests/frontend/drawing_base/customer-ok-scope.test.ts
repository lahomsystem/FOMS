/** 고객컨펌 완료 창에서 생산할 제품과 공장으로 갈 도면을 고르는 일. */

import { expect, test } from 'vitest';
import { need, press, textOf, textsOf } from '../support/screen';
import { type Server, json, startServer } from '../support/server';
import { choose, dialog, fill, open, openPage, write } from './customer-screen';

const CONFIRM = 'POST /api/orders/77/confirm-drawing-receipt';
const SUM = '[data-ok-sum]';
const DATA = {
  items: [
    { uid: 'a', name: '<b>옷장</b>', spec: '2400', cancellable: true },
    { uid: 'b', name: '신발장', spec: '', cancellable: true },
    { uid: 'c', name: '책장', cancellable: false },
  ],
  drawings: [
    { key: 'k1', no: 1, filename: '1.png', item_uids: ['a'], item_names: ['옷장'], small_url: '/s/1', view_url: '/v/1' },
    { key: 'k2', no: 2, filename: '2.png', item_uids: ['a', 'b'], item_names: ['옷장', '신발장'], small_url: '', view_url: '/v/2' },
    { key: 'k3', no: 3, filename: '3.png', item_uids: [], item_names: [], view_url: '/v/3' },
  ],
  reasons: [{ value: 'change', label: '마음이 바뀜' }, { value: 'other', label: '기타' }],
};

async function scope(data: unknown = DATA): Promise<{ root: HTMLElement; server: Server }> {
  await openPage();
  const server = startServer();
  const root = dialog('dwCustomerOkModal');
  fill(root, { 'data-order-id': '77', 'data-mode': 'customer' });
  need(root, '[data-ok-scope]').setAttribute('data-ok-scope', typeof data === 'string' ? data : JSON.stringify(data));
  server.on(CONFIRM, () => json({ success: true }));
  open(root);
  return { root, server };
}

const setTo = (root: Element, uid: string, choice: string) => press(root, `[data-ok-set="${choice}"][data-uid="${uid}"]`);
const reason = (root: Element, uid: string, value: string) => press(root, `[data-ok-reason="${value}"][data-uid="${uid}"]`);
const finalOf = (root: Element, key: string) => need<HTMLInputElement>(root, `[data-ok-final="${key}"]`);
const isLocked = (root: Element) => need<HTMLButtonElement>(root, '[data-ok-submit]').disabled;

test('처음에는 모두 만들고 모든 도면을 보낸다', async () => {
  const { root, server } = await scope();
  expect(textsOf(root, '.dw-ok-item__name')).toEqual(['<b>옷장</b>', '신발장', '책장']);
  expect(textsOf(root, '.dw-ok-dw__meta')).toEqual(['옷장', '옷장 · 신발장', '제품 연결 없음']);
  expect([...root.querySelectorAll('.dw-ok-dw__thumb')].map((image) => image.getAttribute('src'))).toEqual(['/s/1', '/v/2', '/v/3']);
  expect(textOf(root, SUM)).toBe('생산 3개 · 최종 생산 도면 3장');
  expect(need(root, SUM).classList.contains('is-warn')).toBe(false);
  await press(root, '[data-ok-submit]');
  expect(server.requests.map((sent) => sent.body)).toEqual([
    { customer_ok: true, customer_ok_note: null, final_drawing_keys: ['k1', 'k2', 'k3'], cancel_items: [] },
  ]);
});

test('제품을 취소하면 그 제품만의 도면은 빠지고 잠기며, 까닭을 골라야 보낼 수 있다', async () => {
  const { root, server } = await scope();
  await setTo(root, 'a', 'cancel');
  expect([finalOf(root, 'k1').checked, finalOf(root, 'k1').disabled]).toEqual([false, true]);
  expect([finalOf(root, 'k2').checked, finalOf(root, 'k2').disabled]).toEqual([true, false]);
  expect(textsOf(root, '.dw-ok-dw__chip')).toContain('취소 제품 — 자동 제외');
  expect(isLocked(root)).toBe(true);
  expect(textOf(root, SUM)).toContain('취소 사유를 골라 주세요. 기타는 메모도 적어 주세요.');
  await reason(root, 'a', 'change');
  expect(isLocked(root)).toBe(false);
  expect(textOf(root, SUM)).toBe('생산 2개 · 최종 생산 도면 2장 · 취소 1개 → 견적·금액은 주문 화면에서 따로 고쳐 주세요.');
  await press(root, '[data-ok-submit]');
  expect(server.requests.map((sent) => sent.body)).toEqual([
    { customer_ok: true, customer_ok_note: null, final_drawing_keys: ['k2', 'k3'], cancel_items: [{ uid: 'a', reason: 'change', note: null }] },
  ]);
});

test('까닭이 기타면 메모도 적어야 하고, 적는 동안 글칸을 다시 그리지 않는다', async () => {
  const { root, server } = await scope();
  await setTo(root, 'b', 'cancel');
  await reason(root, 'b', 'other');
  const note = need<HTMLInputElement>(root, '[data-ok-note="b"]');
  expect(isLocked(root)).toBe(true);
  write(note, ' 다른 곳에서 삼 ');
  expect(need(root, '[data-ok-note="b"]')).toBe(note);
  expect(isLocked(root)).toBe(false);
  await press(root, '[data-ok-submit]');
  expect(server.requests[0]?.body).toMatchObject({ cancel_items: [{ uid: 'b', reason: 'other', note: '다른 곳에서 삼' }] });
});

test('취소를 되돌리면 함께 빠졌던 도면도 돌아온다', async () => {
  const { root } = await scope();
  await setTo(root, 'a', 'cancel');
  await setTo(root, 'b', 'cancel');
  expect(finalOf(root, 'k2').checked).toBe(false);
  await setTo(root, 'b', 'make');
  expect(finalOf(root, 'k2').checked).toBe(true);
  expect(finalOf(root, 'k1').checked).toBe(false);
  await setTo(root, 'a', 'make');
  expect(finalOf(root, 'k1').checked).toBe(true);
  expect(isLocked(root)).toBe(false);
});

test('취소할 수 없는 제품은 취소 단추가 잠겨 있다', async () => {
  const { root } = await scope();
  expect(need<HTMLButtonElement>(root, '[data-ok-set="cancel"][data-uid="c"]').disabled).toBe(true);
  expect(need<HTMLButtonElement>(root, '[data-ok-set="cancel"][data-uid="a"]').disabled).toBe(false);
});

test('만들 제품이 하나도 없으면 막는다', async () => {
  const { root } = await scope({ ...DATA, items: DATA.items.slice(0, 1), drawings: [] });
  await setTo(root, 'a', 'cancel');
  expect(textOf(root, SUM)).toContain('생산할 제품이 없어요. 전부 취소라면 주문 취소로 처리해 주세요.');
  expect(isLocked(root)).toBe(true);
});

test('공장으로 갈 도면을 모두 빼면 막는다', async () => {
  const { root } = await scope();
  choose(finalOf(root, 'k1'), false);
  expect(textOf(root, SUM)).toBe('생산 3개 · 최종 생산 도면 2장');
  choose(finalOf(root, 'k2'), false);
  choose(finalOf(root, 'k3'), false);
  expect(textOf(root, SUM)).toContain('공장으로 갈 도면을 하나 이상 골라 주세요.');
  expect(isLocked(root)).toBe(true);
});

test('막힌 채로 보내려 하면 까닭만 적고 보내지 않는다', async () => {
  const { root, server } = await scope();
  await setTo(root, 'a', 'cancel');
  need<HTMLButtonElement>(root, '[data-ok-submit]').disabled = false;
  await press(root, '[data-ok-submit]');
  expect(server.requests).toHaveLength(0);
  expect(textOf(root, '[data-ok-error]')).toBe('취소 사유를 골라 주세요. 기타는 메모도 적어 주세요.');
});

test('창을 다시 열면 고른 것이 처음으로 돌아간다', async () => {
  const { root } = await scope();
  await setTo(root, 'a', 'cancel');
  open(root);
  expect(textOf(root, SUM)).toBe('생산 3개 · 최종 생산 도면 3장');
});

test('실린 값을 읽지 못하면 고르는 값 없이 확정만 보낸다', async () => {
  const { root, server } = await scope('{깨짐');
  await press(root, '[data-ok-submit]');
  expect(server.requests.map((sent) => sent.body)).toEqual([{ customer_ok: true, customer_ok_note: null }]);
});
