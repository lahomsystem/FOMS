import { expect, it } from 'vitest';
import { isShown, need, press, settled, textOf } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import { DEPARTMENT, LIST, openOps, row } from './ops-screen';

const CONFIRM = 'POST /api/orders/101/payment-confirm';
const CLAIM = 'POST /api/orders/101/settlement/issue';
const CONFIRM_BUTTON = '[data-settlement-ops-confirm="101"]';
const TITLE = '[data-settlement-ops-notice-title]';
const DETAIL = '[data-settlement-ops-notice-detail]';
const FORM = '[data-settlement-ops-issue-form]';
const DONE = json({ success: true, data: {} });

function fillClaim(shell: HTMLElement, department: string, amount: string, reason: string): void {
  need<HTMLSelectElement>(shell, '[data-settlement-ops-issue-department]').value = department;
  need<HTMLInputElement>(shell, '[data-settlement-ops-issue-amount]').value = amount;
  need<HTMLInputElement>(shell, '[data-settlement-ops-issue-reason]').value = reason;
}

async function submitClaim(shell: HTMLElement): Promise<void> {
  need(shell, FORM).dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
  await settled();
}

async function openClaim() {
  const { shell, server } = await openOps();
  await press(shell, '[data-settlement-ops-issue="101"]');
  return { shell, server };
}

it('입금 확인을 누르면 그 주문의 잔금을 확인했다고 한 번 보내고 목록을 다시 받는다', async () => {
  const { shell, server } = await openOps();
  server.on(CONFIRM, () => DONE);

  await press(shell, CONFIRM_BUTTON);

  expect(server.sentTo(CONFIRM).map((sent) => sent.body)).toEqual([{ type: 'balance', confirmed: true }]);
  expect(server.sentTo(LIST)).toHaveLength(2);
  expect(textOf(shell, TITLE)).toBe('잔금 입금을 확인했습니다.');
  expect(textOf(shell, DETAIL)).toBe('시험손님가 #101 — 목록을 다시 읽었습니다.');
});

it('입금 확인은 저장하는 동안에도, 목록을 다시 받는 동안에도 두 번 가지 않는다', async () => {
  const { shell, server } = await openOps();
  const saving = delayed();
  const reading = delayed();
  server.on(CONFIRM, () => saving.reply);
  server.on(LIST, () => reading.reply);

  const button = need(shell, CONFIRM_BUTTON);
  button.click();
  button.click();
  saving.send(DONE);
  await settled();
  button.click();
  await settled();
  expect(server.sentTo(CONFIRM)).toHaveLength(1);

  reading.send(json({ success: true, data: { rows: [row()] } }));
  await settled();
  await press(shell, CONFIRM_BUTTON);
  expect(server.sentTo(CONFIRM)).toHaveLength(2);
});

it('비용 청구는 고른 부서 · 금액 · 앞뒤 빈칸을 뗀 사유를 보내고 양식을 비워 닫는다', async () => {
  const { shell, server } = await openClaim();
  server.on(CLAIM, () => DONE);
  fillClaim(shell, DEPARTMENT.code, '35000', '  시험 사유  ');

  await submitClaim(shell);

  expect(server.sentTo(CLAIM).map((sent) => sent.body))
    .toEqual([{ department: DEPARTMENT.code, amount: 35000, reason: '시험 사유' }]);
  expect(textOf(shell, TITLE)).toBe('정산 비용 청구를 기록했습니다.');
  expect(isShown(shell, FORM)).toBe(false);
  expect(need<HTMLInputElement>(shell, '[data-settlement-ops-issue-amount]').value).toBe('');
  expect(server.sentTo(LIST)).toHaveLength(2);
});

it('비용 청구를 잇달아 눌러도 한 번만 간다', async () => {
  const { shell, server } = await openClaim();
  const saving = delayed();
  server.on(CLAIM, () => saving.reply);
  fillClaim(shell, DEPARTMENT.code, '35000', '시험 사유');

  await submitClaim(shell);
  await submitClaim(shell);
  expect(need<HTMLButtonElement>(shell, '[data-settlement-ops-issue-submit]').disabled).toBe(true);
  saving.send(DONE);
  await settled();

  expect(server.sentTo(CLAIM)).toHaveLength(1);
  expect(need<HTMLButtonElement>(shell, '[data-settlement-ops-issue-submit]').disabled).toBe(false);
});

it.each([
  ['부서가 빠지면', '', '', '', '귀속 부서를 고르세요.'],
  ['금액이 빠지면', DEPARTMENT.code, '', '', '청구 금액을 숫자로 입력하세요.'],
  ['금액이 0 이면', DEPARTMENT.code, '0', '시험 사유', '청구 금액을 숫자로 입력하세요.'],
  ['사유가 빈칸뿐이면', DEPARTMENT.code, '35000', '   ', '사유를 입력하세요.'],
])('비용 청구에서 %s 보내지 않고 무엇을 적어야 하는지 알린다', async (_when, department, amount, reason, title) => {
  const { shell, server } = await openClaim();
  fillClaim(shell, department, amount, reason);

  await submitClaim(shell);

  expect(server.sentTo(CLAIM)).toHaveLength(0);
  expect(textOf(shell, TITLE)).toBe(title);
  expect(textOf(shell, DETAIL)).toBe('세 항목이 모두 있어야 청구가 기록됩니다.');
  expect(isShown(shell, FORM)).toBe(true);
});

it.each([
  ['권한이 없으면', json({ success: false }, 403), '이 목록을 볼 권한이 없습니다. 관리자에게 권한을 요청하세요.'],
  ['서버가 까닭을 적어 보내면', json({ success: false, error: '이미 청구한 주문입니다.' }, 400), '이미 청구한 주문입니다.'],
  ['JSON 이 아닌 답이면', page(500), '서버 응답 오류 (HTTP 500)'],
  ['인터넷이 끊기면', cut, '네트워크 오류입니다. 잠시 후 다시 시도하세요.'],
])('저장이 안 됐을 때 %s 까닭을 알리고, 적은 것을 남겨 다시 보낼 수 있게 한다', async (_when, answer, detail) => {
  const { shell, server } = await openClaim();
  server.on(CLAIM, () => answer);
  fillClaim(shell, DEPARTMENT.code, '35000', '시험 사유');

  await submitClaim(shell);

  expect(textOf(shell, TITLE)).toBe('정산 청구에 실패했습니다.');
  expect(textOf(shell, DETAIL)).toBe(detail);
  expect(need<HTMLInputElement>(shell, '[data-settlement-ops-issue-amount]').value).toBe('35000');

  server.on(CLAIM, () => DONE);
  await submitClaim(shell);
  expect(server.sentTo(CLAIM)).toHaveLength(2);
});
