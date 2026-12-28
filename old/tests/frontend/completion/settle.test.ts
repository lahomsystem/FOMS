/** 비용 청구 창. 금액의 부호가 뒤집히면 정산에서 뺄 돈이 더해진다. */

import { expect, it } from 'vitest';
import { need, press, settled, textsOf } from '../support/screen';
import { cut, delayed, json } from '../support/server';
import { DETAIL, fill, leaveScreen, openCompletion, order, visit } from './completion-screen';

const PEOPLE = 'GET /erp/api/users';
const CLAIM = 'POST /api/orders/101/settlement/issue';
const MODAL = '#erp-settlement-modal';
const SUBMIT = '#erp-settlement-submit';
const PERSON = '#erp-settlement-charge-to-user';
const PERSON_BOX = '#erp-settlement-charge-to-wrapper';

async function openClaim() {
  const screen = await openCompletion({ canFinance: true }, { orders: [order()] });
  screen.server.on(PEOPLE, () => json({ success: true, users: [{ id: 7, name: '시험직원가' }, { id: 31, name: '' }] }));
  await press(screen.root, '[data-action="open-settlement-modal"]');
  return screen;
}

async function fillClaim(department: string, amount: string, reason: string): Promise<void> {
  await fill(document, '#erp-settlement-department', department);
  await fill(document, '#erp-settlement-amount', amount);
  await fill(document, '#erp-settlement-reason', reason);
}

function isOpen(): boolean {
  return need(document, MODAL).classList.contains('show');
}

it.each(['50000', '-50000'])('차감 금액에 %s 을 적어도 늘 빼는 돈으로 보낸다', async (typed) => {
  const { server, alerts } = await openClaim();
  server.on(CLAIM, () => json({ success: true }));
  await fillClaim('SALES', typed, '치수를 잘못 적음');
  await fill(document, PERSON, '7');

  await press(document, SUBMIT);

  expect(server.sentTo(CLAIM).map((sent) => sent.body)).toEqual([
    { department: 'SALES', amount: -50000, reason: '치수를 잘못 적음', charge_to_user_id: 7 },
  ]);
  expect(alerts).toEqual(['비용 청구가 등록되었습니다.']);
  expect(isOpen()).toBe(false);
});

it('부서를 고르면 그 부서 사람을 받아 채우고, 이름이 빈 사람은 번호로 적는다', async () => {
  const { server } = await openClaim();

  await fill(document, '#erp-settlement-department', 'DRAWING');

  expect(server.sentTo(PEOPLE).map((sent) => sent.query)).toEqual([{ team: 'DRAWING' }]);
  expect(textsOf(document, `${PERSON} option`)).toEqual(['부서만', '시험직원가', '#31']);
  expect(need(document, PERSON_BOX).classList.contains('d-none')).toBe(false);
});

it('귀속 대상이 고객이면 사람 칸을 감추고, 앞서 고른 사람은 보내지 않는다', async () => {
  const { server } = await openClaim();
  server.on(CLAIM, () => json({ success: true }));
  await fillClaim('SALES', '30000', '손님이 바꿔 달라고 함');
  await fill(document, PERSON, '7');
  await fill(document, '#erp-settlement-department', 'CUSTOMER');

  await press(document, SUBMIT);

  expect(need(document, PERSON_BOX).classList.contains('d-none')).toBe(true);
  expect(server.sentTo(CLAIM).map((sent) => sent.body)).toEqual([
    { department: 'CUSTOMER', amount: -30000, reason: '손님이 바꿔 달라고 함' },
  ]);
});

it.each([['', '50000', '까닭'], ['CUSTOMER', '', '까닭'], ['CUSTOMER', '50000', ' ']])(
  '부서 "%s" · 금액 "%s" · 사유 "%s" 처럼 하나라도 비면 보내지 않고 알린다',
  async (department, amount, reason) => {
    const { server, alerts } = await openClaim();
    await fillClaim(department, amount, reason);

    await press(document, SUBMIT);

    expect(server.sentTo(CLAIM)).toEqual([]);
    expect(alerts).toEqual(['귀속 부서, 금액, 사유를 모두 입력해주세요.']);
  },
);

it.each([
  ['서버가 준 까닭', json({ success: false, message: '이미 마감한 달입니다.' }, 409), '이미 마감한 달입니다.'],
  ['까닭 없는 거절', json({ success: false }, 400), '등록에 실패했습니다.'],
  ['인터넷이 끊긴 것', cut, '요청 중 오류가 발생했습니다.'],
])('%s 을 알리고, 적은 것을 둔 채 다시 누를 수 있게 한다', async (_name, answer, text) => {
  const { server, alerts } = await openClaim();
  server.on(CLAIM, () => answer);
  await fillClaim('CUSTOMER', '50000', '까닭');

  await press(document, SUBMIT);

  expect(alerts).toEqual([text]);
  expect(isOpen()).toBe(true);
  expect(need<HTMLButtonElement>(document, SUBMIT).disabled).toBe(false);
});

it('등록이 끝나기 전에 또 눌러도 한 번만 보낸다', async () => {
  const { server } = await openClaim();
  const slow = delayed();
  server.on(CLAIM, () => slow.reply);
  await fillClaim('CUSTOMER', '50000', '까닭');

  await press(document, SUBMIT);
  await press(document, SUBMIT);
  slow.send(json({ success: true }));
  await settled();

  expect(server.sentTo(CLAIM)).toHaveLength(1);
});

it.each([
  ['완료된 집', { orders: [order()] }],
  ['다녀온 AS', { as_visits: [visit()] }],
])('%s의 비용 청구 단추는 돈을 다룰 권한이 있을 때만 있다', async (_name, list) => {
  const seen: number[] = [];
  for (const canFinance of [true, false]) {
    const { root } = await openCompletion({ canFinance }, list);
    seen.push(root.querySelectorAll(`${DETAIL} [data-action="open-settlement-modal"]`).length);
    leaveScreen(root);
  }

  expect(seen).toEqual([1, 0]);
});
