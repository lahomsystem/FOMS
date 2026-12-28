/** 영업 수수료 탭의 차감 창: 넣기 · 취소와 그 거절을 옛 스크립트와 견준다. */

import { expect, it } from 'vitest';
import { need, settled } from '../support/screen';
import { cut, delayed, json, page, type Server } from '../support/server';
import { answer, bad, change, expectSame, good, inputOf, keep, ROW, ROWS } from './support';

const ISSUE = 'POST /api/orders/101/settlement/issue';
const VOID = 'POST /api/orders/101/settlement/deductions/5/void';
const DED_ROW = {
  ...ROW, deduction_total: -30000,
  deductions: [{ id: 5, amount: -30000, reason: '<b>파손</b>' }, { amount: -1000 }],
};
const setup = (server: Server): void => {
  server.on(ROWS, () => good({ rows: [DED_ROW, { ...ROW, order_id: 102, customer_name: '' }] }));
};

const at = (root: HTMLElement, name: string): HTMLInputElement =>
  need<HTMLInputElement>(root, `[data-settlement-cm-${name}]`);
async function click(root: HTMLElement, selector: string): Promise<void> {
  need(root, selector).click();
  await settled();
  keep(root);
}
const open = (root: HTMLElement, id = 101): Promise<void> => click(root, `[data-settlement-cm-ded="${id}"]`);
async function add(root: HTMLElement, amount: string, reason: string): Promise<void> {
  at(root, 'ded-amount').value = amount;
  at(root, 'ded-reason').value = reason;
  await click(root, '[data-settlement-cm-ded-add]');
}
const voidFirst = (root: HTMLElement): Promise<void> => click(root, '[data-settlement-cm-ded-void="5"]');

it('차감 창을 열고 닫는다. 차감이 없는 줄과 있는 줄', () => expectSame(async (root) => {
  await open(root);
  at(root, 'ded-amount').value = '777';
  await click(root, '[data-settlement-cm-ded-close]');
  await open(root, 102);
  await click(root, '[data-settlement-cm-ded-close]');
  await open(root);
}, { setup }));

it('빈 값과 틀린 값은 보내지 않는다', async () => {
  const sent = await expectSame(async (root) => {
    await open(root);
    for (const amount of ['', '  ', '가', '0', '1.5원쯤']) await add(root, amount, '까닭');
    for (const reason of ['', '   ']) await add(root, '1000', reason);
  }, { setup });
  expect(sent.filter((each) => each.method === 'POST')).toEqual([]);
});

it('차감을 넣으면 음수로 보내고 창을 닫고 표를 다시 받는다. Enter 로도 넣는다', async () => {
  const sent = await expectSame(async (root, server) => {
    server.on(ISSUE, () => good({}));
    await open(root);
    await add(root, ' 12,000원 ', '  유리 파손  ');
    await open(root);
    const reason = at(root, 'ded-reason');
    at(root, 'ded-amount').value = '500';
    reason.value = '까닭';
    for (const more of [{ isComposing: true }, {}]) {
      reason.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true, ...more }));
      await settled();
      keep(root);
    }
  }, { setup });
  expect(sent.filter((each) => each.method === 'POST').map((each) => each.body)).toEqual([
    { department: 'SALES', amount: -12000, reason: '유리 파손', charge_to_user_id: 9 },
    { department: 'SALES', amount: -500, reason: '까닭', charge_to_user_id: 9 },
  ]);
});

it('넣기가 거절되거나 끊기면 창에 까닭을 적고 다시 보낼 수 있다', async () => {
  for (const reply of [bad(400, '금액이 커요.'), bad(403, null), bad(409, '겹쳤어요.'), page(500), cut, json({ success: false })]) {
    await expectSame(async (root, server) => {
      server.on(ISSUE, () => reply);
      await open(root);
      await add(root, '1000', '까닭');
      server.on(ISSUE, () => good({}));
      await add(root, '1000', '까닭');
    }, { setup });
  }
});

it('보내는 동안 단추를 잠가 두 번 보내지 않는다', async () => {
  const sent = await expectSame(async (root, server) => {
    const slow = delayed();
    server.on(ISSUE, () => slow.reply);
    await open(root);
    await add(root, '1000', '까닭');
    await add(root, '2000', '까닭');
    at(root, 'ded-reason').dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
    await click(root, '[data-settlement-cm-ded-close]');
    slow.send(good({}));
    await settled();
  }, { setup });
  expect(sent.filter((each) => each.method === 'POST')).toHaveLength(1);
});

it('차감 취소: 묻는 창에서 그만두거나 비우면 보내지 않고, 적으면 보낸다', async () => {
  const sent = await expectSame(async (root, server) => {
    server.on(VOID, () => good({}));
    await open(root);
    for (const reason of [null, '', '   ']) {
      answer(reason);
      await voidFirst(root);
    }
    await click(root, '[data-settlement-cm-ded-void=""]');
    answer(' 잘못 넣음 ');
    await voidFirst(root);
  }, { setup });
  expect(sent.filter((each) => each.method === 'POST').map((each) => each.body)).toEqual([{ reason: '잘못 넣음' }]);
});

it('차감 취소가 거절되거나 끊길 때', async () => {
  for (const reply of [bad(400, '이미 취소했어요.'), bad(409, null), page(502), cut]) {
    await expectSame(async (root, server) => {
      server.on(VOID, () => reply);
      await open(root);
      answer('까닭');
      await voidFirst(root);
    }, { setup });
  }
});

it('저장한 줄의 차감 창은 새 값으로 열린다', () => expectSame(async (root, server) => {
  server.on('PUT /api/sales-commission/inputs/101', () => good({ row: { ...DED_ROW, deductions: [], install_cost: 1 } }));
  await change(root, inputOf(root, 101), '1');
  await open(root);
}, { setup }));
