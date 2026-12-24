/** 완료된 집에 AS 를 접수하는 작은 창. */

import { expect, it, vi } from 'vitest';
import { need, press, settled, textOf } from '../support/screen';
import { cut, json } from '../support/server';
import { AS_BOX, LIST, listAnswer, openAs, openCompletion, order } from './completion-screen';

const REGISTER = 'POST /api/orders/101/as/register';
const SHEET = '.foms-cmp-sheet';
const MESSAGE = `${SHEET} [data-sheet-msg]`;

async function openSheet() {
  const screen = await openCompletion({}, { orders: [order()] });
  await press(screen.root, '[data-cmp-as="101"]');
  return screen;
}

async function submit(content: string): Promise<void> {
  need<HTMLTextAreaElement>(document, `${SHEET} textarea`).value = content;
  need(document, `${SHEET} form`).dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
  await settled();
}

it('고칠 것을 적어 접수하면 창을 닫고 AS 칸에 그 집을 보인다', async () => {
  const { root, server, toasts } = await openSheet();
  server.on(REGISTER, () => json({ success: true }));
  server.on(LIST, () => listAnswer({ orders: [openAs({ id: 101 })] }));

  await submit('  문짝이 처짐  ');

  expect(server.sentTo(REGISTER).map((sent) => sent.body)).toEqual([
    { as_content: '문짝이 처짐', source_screen: 'erp_completion_dashboard' },
  ]);
  expect(document.querySelector(SHEET)).toBeNull();
  expect(toasts).toEqual(['AS 를 접수했습니다']);
  expect(need(root, AS_BOX).querySelector('[data-cmp-pick="101"]')).not.toBeNull();
});

it('적지 않고 누르면 보내지 않고 적어 달라고 알린다', async () => {
  const { server } = await openSheet();

  await submit('   ');

  expect(server.sentTo(REGISTER)).toEqual([]);
  expect(need(document, MESSAGE).hidden).toBe(false);
  expect(textOf(document, MESSAGE)).toBe('고칠 것을 적어 주세요.');
});

it.each([
  ['까닭을 message 로 주면', { success: false, message: '이미 접수된 주문입니다.' }, '이미 접수된 주문입니다.'],
  ['까닭을 error 로 주면', { success: false, error: '권한이 없습니다.' }, '권한이 없습니다.'],
  ['까닭을 주지 않으면', { success: false }, 'AS 접수를 하지 못했습니다.'],
])('서버가 %s 그에 맞는 글을 보이고, 적은 글을 남겨 다시 누를 수 있게 한다', async (_case, answer, message) => {
  const { server, toasts } = await openSheet();
  server.on(REGISTER, () => json(answer, 400));

  await submit('문짝이 처짐');

  expect(textOf(document, MESSAGE)).toBe(message);
  expect(need<HTMLTextAreaElement>(document, `${SHEET} textarea`).value).toBe('문짝이 처짐');
  expect(need<HTMLButtonElement>(document, `${SHEET} [type="submit"]`).disabled).toBe(false);
  expect(toasts).toEqual([]);
});

it('인터넷이 끊겨도 적은 글이 남는다', async () => {
  const { server } = await openSheet();
  server.on(REGISTER, () => cut);

  await submit('문짝이 처짐');

  expect(need(document, MESSAGE).hidden).toBe(false);
  expect(need<HTMLTextAreaElement>(document, `${SHEET} textarea`).value).toBe('문짝이 처짐');
});

it('취소하면 보내지 않고 창만 닫는다', async () => {
  const { server } = await openSheet();

  await press(document, `${SHEET} [data-sheet-cancel]`);

  expect(document.querySelector(SHEET)).toBeNull();
  expect(server.sentTo(REGISTER)).toEqual([]);
});

it('아래에 잠깐 뜨는 알림을 쓸 수 없는 화면이면 알림 창으로 알린다', async () => {
  const { server, alerts } = await openSheet();
  vi.stubGlobal('fomsShowToast', undefined);
  server.on(REGISTER, () => json({ success: true }));

  await submit('문짝이 처짐');

  expect(alerts).toEqual(['AS 를 접수했습니다']);
});
