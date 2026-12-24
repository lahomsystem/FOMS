/** 네이버 장부를 거르고 넘기는 일. 고른 조건이 서버에 그대로 가야 한다. */

import { describe, expect, it } from 'vitest';
import { need, setShell, textOf, textsOf } from '../support/screen';
import { delayed } from '../support/server';
import type { Ledger } from '../../../frontend/settlement/channel/model';
import type { Sent } from '../support/server';
import {
  answerTo, answerWith, asked, CHANNEL, choose, keyDown, ledgerFor, openChannel, seen, tap, typeIn, wait,
} from './channel-screen';

const ledgerButton = (name: string): string => `[data-settlement-ch-ledger="${name}"]`;
const TYPE = '[data-settlement-ch-type]';
const BASIS = '[data-settlement-ch-basis]';
const PAGER = '#foms-settle-ch-ledger .s-ch-pager';

const ROWS: Record<string, Ledger['rows']> = {
  case: [
    { product_order_type: 'PROD_ORDER', product_order_type_label: '상품주문' },
    { product_order_type: 'DELIVERY', product_order_type_label: '배송비' },
  ],
  commission: [{ commission_type: 'PAY', commission_type_label: '결제 수수료' }],
  vat_case: [{ detail_type: 'NORMAL', detail_type_label: '일반' }],
};
/** 장부마다 줄이 있고 열 쪽까지 있는 답. */
const paged = (sent: Sent) => ({
  ledger: ledgerFor(sent, {
    rows: ROWS[sent.query.ledger ?? ''] ?? [], pagination: { page: Number(sent.query.page), pages: 10, total: 600 },
  }),
});

describe('조건 고르기', () => {
  it.each([
    ['날짜 기준', BASIS, 'pay', 'basis'],
    ['막대 묶음', '[data-settlement-ch-granularity]', 'week', 'granularity'],
    ['유형', TYPE, 'DELIVERY', 'type'],
  ])('%s: 바꾸면 그 조건으로 첫 쪽부터 묻는다', async (_, selector, value, name) => {
    const { shell, server } = await openChannel({ data: paged });
    await tap(shell, '[data-settlement-ch-page="3"]');
    await choose(shell, selector, value);
    const queries = asked(server);
    expect(queries.slice(1).map((query) => [query.page, query[name]])).toEqual([['3', queries[0]?.[name]], ['1', value]]);
    expect(need<HTMLSelectElement>(shell, selector).value).toBe(value);
  });

  it('서버가 다른 날짜 기준으로 바꿔 답하면 고른 칸도 따라간다', async () => {
    const { shell, server } = await openChannel();
    answerWith(server, (sent) => ({ ledger: ledgerFor(sent, {
      axis: { basis: 'complete', label: '정산 완료일', supported: true, excluded: 0, shifted_out: 0 },
    }) }));
    await choose(shell, BASIS, 'pay');
    expect(need<HTMLSelectElement>(shell, BASIS).value).toBe('complete');
    await tap(shell, ledgerButton('commission'));
    expect(asked(server)[2]?.basis).toBe('complete');
  });

  it.each([
    ['case', []],
    ['commission', ['pay']],
    ['vat', ['expect', 'complete', 'pay']],
  ])('%s 장부에 없는 날짜 기준은 고르지 못한다', async (name, locked) => {
    const { shell } = await openChannel({ data: paged });
    await tap(shell, ledgerButton('commission'));
    await tap(shell, ledgerButton(name));
    const options = Array.from(need<HTMLSelectElement>(shell, BASIS).options);
    expect(options.filter(({ disabled }) => disabled).map(({ value }) => value)).toEqual(locked);
  });
});

describe('장부 바꾸기', () => {
  it('다른 장부를 고르면 유형과 검색어를 비우고 첫 쪽을 묻는다', async () => {
    const { shell, server } = await openChannel({ data: paged });
    await choose(shell, TYPE, 'DELIVERY');
    keyDown(typeIn(shell, '시험손님가'), 'Enter');
    await wait();
    await tap(shell, ledgerButton('vat'));
    expect(asked(server)[2]).toMatchObject({ ledger: 'case', type: 'DELIVERY', q: '시험손님가' });
    expect(asked(server)[3]).toEqual({
      channel: 'NAVER', basis: 'expect', from: '2026-11-16', to: '2026-12-30', granularity: 'day',
      ledger: 'vat_case', page: '1', per_page: '60',
    });
    expect([need(shell, ledgerButton('vat')).getAttribute('aria-pressed'), need<HTMLInputElement>(shell, '[data-settlement-ch-q]').value])
      .toEqual(['true', '']);
  });

  it('예외를 보고 돌아올 때는 받아 둔 장부를 그대로 보인다', async () => {
    const { shell, server } = await openChannel({ data: paged });
    await choose(shell, TYPE, 'DELIVERY');
    await tap(shell, ledgerButton('exceptions'));
    expect([seen(shell, TYPE), seen(shell, '[data-settlement-ch-q]'), seen(shell, BASIS)]).toEqual([false, false, false]);
    expect(textOf(shell, '#foms-settle-ch-ledger .s-ch-tools-lbl')).toBe('예외 원장');
    await tap(shell, ledgerButton('case'));
    expect([asked(server).length, seen(shell, TYPE), need<HTMLSelectElement>(shell, TYPE).value]).toEqual([2, true, 'DELIVERY']);
  });

  it('유형 목록은 같은 장부에서는 보태고, 장부가 바뀌면 새로 모은다', async () => {
    const { shell, server } = await openChannel({ data: paged });
    const names = (): string[] => textsOf(shell, `${TYPE} option`);
    expect(names()).toEqual(['유형 전체', '배송비', '상품주문']);
    answerWith(server, (sent) => ({ ledger: ledgerFor(sent, { rows: [{ settle_type: 'CANCEL', settle_type_label: '취소' }] }) }));
    await choose(shell, TYPE, 'DELIVERY');
    expect(names()).toEqual(['유형 전체', '취소', '배송비', '상품주문']);
    answerWith(server, paged);
    await tap(shell, ledgerButton('commission'));
    expect(names()).toEqual(['유형 전체', '결제 수수료']);
  });
});

describe('찾기', () => {
  it('글자를 멈추고 0.35초 뒤에 한 번만 찾는다', async () => {
    const { shell, server } = await openChannel({ data: paged });
    await tap(shell, '[data-settlement-ch-page="3"]');
    typeIn(shell, '시험');
    await wait(300);
    typeIn(shell, ' 시험손님가 ');
    await wait(340);
    expect(asked(server)).toHaveLength(2);
    await wait(20);
    expect(asked(server).slice(2).map(({ q, page }) => [q, page])).toEqual([['시험손님가', '1']]);
    typeIn(shell, '시험손님가');
    await wait(400);
    expect(asked(server)).toHaveLength(3);
  });

  it('Enter 를 누르면 기다리지 않고 한 번만 찾는다', async () => {
    const { shell, server } = await openChannel();
    keyDown(typeIn(shell, '시험손님가'), 'Enter');
    await wait();
    expect(asked(server)).toHaveLength(2);
    await wait(1000);
    expect(asked(server)).toHaveLength(2);
  });

  it('찾는 동안 이어서 친 글자를 답이 지우지 않는다', async () => {
    const slow = delayed();
    const { shell, server } = await openChannel();
    server.on(CHANNEL, () => slow.reply);
    const field = typeIn(shell, '시험');
    field.focus();
    await wait(350);
    typeIn(shell, '시험손님');
    slow.send(answerTo(server.sentTo(CHANNEL)[1]!));
    await wait();
    expect(need<HTMLInputElement>(shell, '[data-settlement-ch-q]').value).toBe('시험손님');
  });

  it('다른 화면으로 옮기면 기다리던 찾기를 그만둔다', async () => {
    const { shell, server } = await openChannel();
    typeIn(shell, '시험손님가');
    shell.remove();
    document.dispatchEvent(new Event('foms:main-content-swapped'));
    await wait(1000);
    expect(asked(server)).toHaveLength(1);
  });
});

describe('쪽 넘기기', () => {
  it.each([
    [1, ['◂', '1', '2', '3', '…', '10', '▸'], ['◂']],
    [5, ['◂', '1', '…', '3', '4', '5', '6', '7', '…', '10', '▸'], []],
    [10, ['◂', '1', '…', '8', '9', '10', '▸'], ['▸']],
  ])('%i쪽을 보면 앞뒤 두 쪽과 처음 · 끝을 보인다', async (page, marks, blocked) => {
    const { shell } = await openChannel({ data: (sent) => ({
      ledger: ledgerFor(sent, { rows: [{}], pagination: { page, pages: 10, total: 600 } }),
    }) });
    expect(Array.from(need(shell, PAGER).children, (node) => node.textContent)).toEqual(marks);
    expect(textsOf(shell, `${PAGER} button:disabled`)).toEqual(blocked);
    expect(textsOf(shell, `${PAGER} [aria-current="page"]`)).toEqual([String(page)]);
  });

  it('누른 쪽을 조건 그대로 묻고, 보고 있는 쪽은 다시 묻지 않는다', async () => {
    const { shell, server } = await openChannel({ data: paged });
    await choose(shell, TYPE, 'DELIVERY');
    await tap(shell, `${PAGER} button:last-child`);
    await tap(shell, `${PAGER} [aria-current="page"]`);
    await tap(shell, `${PAGER} button`);
    expect(asked(server).slice(2).map(({ page, type }) => [page, type])).toEqual([['2', 'DELIVERY'], ['1', 'DELIVERY']]);
  });

  it('서버가 누른 쪽 대신 첫 쪽을 주면, 그 쪽을 다시 누를 수 있다', async () => {
    const { shell, server } = await openChannel({ data: (sent) => ({
      ledger: ledgerFor(sent, { rows: [{}], pagination: { page: 1, pages: 3, total: 150 } }),
    }) });
    await tap(shell, '[data-settlement-ch-page="2"]');
    await tap(shell, '[data-settlement-ch-page="2"]');
    expect(asked(server).map(({ page }) => page)).toEqual(['1', '2', '2']);
  });

  it('한 쪽뿐이면 단추 없이 건수와 걸린 조건만 적는다', async () => {
    const { shell } = await openChannel({ data: (sent) => ({
      ledger: ledgerFor(sent, { rows: ROWS.case!, pagination: { page: 1, pages: 1, total: 2 } }),
    }) });
    await choose(shell, TYPE, 'DELIVERY');
    keyDown(typeIn(shell, '시험손님가'), 'Enter');
    await wait();
    expect(shell.querySelectorAll('[data-settlement-ch-page]')).toHaveLength(0);
    const foot = textOf(shell, '#foms-settle-ch-ledger .s-ch-foot');
    for (const part of ['총 2건', '60건 / 페이지', '유형 필터 적용 중', '검색어 "시험손님가"']) expect(foot).toContain(part);
  });

  it('기간을 바꾸면 보던 쪽을 잊고 첫 쪽부터 묻는다', async () => {
    const { shell, server } = await openChannel({ data: paged });
    await tap(shell, '[data-settlement-ch-page="3"]');
    setShell(shell, { range: '2026-10-01..2026-10-31' });
    await wait();
    expect(asked(server)[2]).toMatchObject({ from: '2026-10-01', to: '2026-10-31', page: '1' });
  });
});
