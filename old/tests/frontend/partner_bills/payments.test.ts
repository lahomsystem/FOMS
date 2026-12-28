/** 입금 장부. 잔액과 입금 목록을 보이고, 기록하고, 지운다. */

import { expect, it } from 'vitest';
import template from '../../../templates/partner_bills/partials/statements_body.html?raw';
import { need, settled, textOf, textsOf } from '../support/screen';
import { json } from '../support/server';
import type { Server } from '../support/server';
import { answerWith, mount, open, pressNamed } from './bills-screen';

const PAY = '/api/partner-payments';
const ledger = {
  org_id: 4, balance: 750000, orgs: [{ id: 3, name: '시험협력사 나' }, { id: 4, name: '시험협력사 가' }],
  statements: [{ id: 5, date: '2026-12-10', doc_no: 'S-5', left: 250000 }],
  payments: [
    { id: 11, paid_on: '2026-12-11', amount: 300000, doc_no: null, memo: '은행', voided: false, void_reason: '' },
    { id: 10, paid_on: '2026-12-09', amount: 1000, doc_no: 'S-5', memo: '', voided: true, void_reason: '잘못 적음' },
  ],
};

async function openPayments(prepare: (server: Server) => void = () => undefined) {
  const root = mount(template, '[data-pay-root]', { 'data-api': PAY });
  const server = await open(() => import('../../../frontend/partner_bills/payments/main'), (s) => {
    s.on(`GET ${PAY}`, () => json({ success: true, data: ledger }));
    prepare(s);
  });
  const field = (name: string): HTMLInputElement => need<HTMLInputElement>(root, `[name="${name}"]`);
  const submit = async (): Promise<void> => {
    need(root, '[data-pay-form]').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    await settled();
  };
  return { root, server, field, submit };
}

it('잔액과 덜 받은 명세서, 지운 입금의 까닭을 보인다', async () => {
  const { root } = await openPayments();

  expect(textOf(root, '[data-pay-balance]')).toBe('지금 잔액 750,000원');
  expect(textsOf(root, '[data-pay-statements] option')).toEqual(['고르지 않음 (오래된 명세서부터 채움)', '2026-12-10 · S-5 · 남은 250,000원']);
  expect(textsOf(root, '[data-pay-list] tbody tr:nth-child(1) td')).toEqual(['2026-12-11', '300,000원', '-', '은행', '지우기']);
  expect(textsOf(root, '[data-pay-list] tbody tr:nth-child(2) td')).toEqual(['2026-12-09', '1,000원', 'S-5', ' · 지움: 잘못 적음'.trim(), '']);
});

it('적은 금액을 고른 협력사 앞으로 보내고 칸을 비운다', async () => {
  const { root, server, field, submit } = await openPayments((s) => s.on(`POST ${PAY}`, () => json({ success: true, data: { ...ledger, balance: 1 } })));
  field('paid_on').value = '2026-12-16';
  field('amount').value = '250,000';
  field('statement_id').value = '5';
  field('memo').value = '입금자';

  await submit();

  expect(server.sentTo(`POST ${PAY}`).map((sent) => sent.body)).toEqual([
    { org_id: 4, paid_on: '2026-12-16', amount: '250,000', statement_id: '5', memo: '입금자' }]);
  expect([field('amount').value, field('memo').value]).toEqual(['', '']);
  expect(textOf(root, '[data-pay-balance]')).toBe('지금 잔액 1원');
  expect(textOf(root, '[data-pay-status]')).toBe('입금을 기록했습니다.');
});

it('막히면 적은 금액을 남기고 까닭을 보인다', async () => {
  const { root, field, submit } = await openPayments((s) => s.on(`POST ${PAY}`, () => json({ success: false, error: '금액을 확인해 주세요' })));
  field('amount').value = '0';

  await submit();

  expect(field('amount').value).toBe('0');
  expect(textOf(root, '[data-pay-status]')).toBe('금액을 확인해 주세요');
});

it('까닭을 적어야만 입금을 지운다', async () => {
  const { root, server } = await openPayments((s) => s.on(`POST ${PAY}/11/void`, () => json({ success: true, data: ledger })));

  answerWith('prompt', null);
  await pressNamed(root, '지우기');
  expect(server.sentTo(`POST ${PAY}/11/void`)).toEqual([]);

  answerWith('prompt', '두 번 적음');
  await pressNamed(root, '지우기');
  expect(server.sentTo(`POST ${PAY}/11/void`).map((sent) => sent.body)).toEqual([{ reason: '두 번 적음' }]);
});

it('협력사가 하나도 없으면 입금을 보내지 않는다', async () => {
  const { server, submit } = await openPayments((s) => s.on(`GET ${PAY}`,
    () => json({ success: true, data: { ...ledger, org_id: null, orgs: [], statements: [], payments: [] } })));

  await submit();

  expect(server.requests.map((sent) => sent.method)).toEqual(['GET']);
});
