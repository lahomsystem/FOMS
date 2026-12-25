/** 명세서 목록. 발행 대기와 발행함을 보이고, 찾고, 한꺼번에 발행한다. */

import { expect, it, onTestFinished } from 'vitest';
import template from '../../../templates/partner_bills/partials/statements_body.html?raw';
import { need, press, textOf, textsOf } from '../support/screen';
import { cut, delayed, json } from '../support/server';
import type { Server } from '../support/server';
import { answerWith, API, mount, open, pressNamed, type, watchLeaving } from './bills-screen';

const waiting = { order_id: 101, org_name: '시험협력사', customer_name: '시험손님가', date: '2026-12-17', bucket: 'soon', products: 2, total: 1250000,
  complete: true, custom_open: 0, revision: false, needs: [], draft_id: null };
const needsMoney = { ...waiting, order_id: 102, customer_name: '시험 손님나', bucket: 'none', date: '', total: null, complete: false, custom_open: 2,
  revision: true, needs: ['선반 금액'], draft_id: 9 };
const issued = { order_id: 103, org_name: '시험협력사', customer_name: '시험손님다', date: '2026-12-10', id: 5, doc_no: 'S-5', status: 'ISSUED',
  status_text: '발행', total: 500000 };

const rows = (list: object[]) => () => json({ success: true, data: { rows: list } });

async function openList(prepare: (server: Server) => void = () => undefined, focus = '') {
  const root = mount(template, '[data-ps-root]', { 'data-api': API, 'data-page': '/erp/statements', 'data-ps-focus-order': focus });
  const server = await open(() => import('../../../frontend/partner_bills/list/main'), (s) => {
    s.on(`GET ${API}/pending`, rows([needsMoney, waiting]));
    s.on(`GET ${API}/fill`, rows([]));
    s.on(`GET ${API}/issued`, rows([issued]));
    prepare(s);
  });
  return { root, server };
}

it('출고가 가까운 묶음부터 보이고 금액이 빈 줄 수를 알린다', async () => {
  const { root } = await openList();

  expect(textsOf(root, '.foms-ps__bucket')).toEqual(['내일까지 출고 · 1건', '출고일 없음 · 1건']);
  expect(textsOf(root, '[data-ps-order="101"] td').slice(0, 6)).toEqual(['2026-12-17', '시험협력사', '시험손님가', '2개', '1,250,000원', '자동 완성']);
  expect(textsOf(root, '[data-ps-order="102"] td').slice(0, 6)).toEqual(['-', '시험협력사', '시험 손님나', '2개', '', '금액 필요 2줄 · 수정본']);
  expect(need(root, '[data-ps-fill]').hidden).toBe(true);
  expect(textsOf(root, '[data-ps-order="103"] td')[0]).toBe('2026-12-10');
  expect(root.querySelector('[data-ps-order="102"] [title]')?.getAttribute('title')).toBe('선반 금액');
  expect(root.querySelector('[data-ps-order="101"] [title]')).toBeNull();
});

it('띄어쓰기를 가리지 않고 고객 이름으로 줄을 거른다', async () => {
  const { root } = await openList();

  await type(need<HTMLInputElement>(root, '[data-ps-search]'), '손님나');

  expect(need(root, '[data-ps-order="102"]').hidden).toBe(false);
  expect(need(root, '[data-ps-order="101"]').hidden).toBe(true);
  expect(need(root, '[data-ps-order="103"]').hidden).toBe(true);
});

it('명세서 만들기를 누르면 초안을 만들어 그 명세서로 간다', async () => {
  const went = watchLeaving();
  const { root, server } = await openList((s) => s.on(`POST ${API}/orders/101/draft`, () => json({ success: true, data: { id: 44 } })));

  await press(root, '[data-ps-order="101"] button');

  expect(server.sentTo(`POST ${API}/orders/101/draft`)).toHaveLength(1);
  expect(went).toEqual(['/erp/statements/44']);
});

it('초안을 만들지 못하면 까닭을 보이고 다시 누를 수 있다', async () => {
  const went = watchLeaving();
  const { root } = await openList((s) => s.on(`POST ${API}/orders/101/draft`, () => json({ success: false, error: '옵션이 바뀌었습니다' })));

  await press(root, '[data-ps-order="101"] button');

  expect(textOf(root, '[data-ps-status]')).toBe('옵션이 바뀌었습니다');
  expect(need<HTMLButtonElement>(root, '[data-ps-order="101"] button').disabled).toBe(false);
  expect(went).toEqual([]);
});

it('한꺼번에 발행하면 몇 건이 됐고 무엇이 막혔는지 알리고 목록을 다시 받는다', async () => {
  answerWith('confirm', true);
  const { root, server } = await openList((s) => s.on(`POST ${API}/issue-complete`,
    () => json({ success: true, data: { issued: [{}, {}], skipped: [{ error: '금액 없음' }] } })));

  await pressNamed(root, '자동 완성만 한꺼번에 발행');

  expect(textOf(root, '[data-ps-status]')).toBe('2건 발행했습니다. 1건은 막혔습니다: 금액 없음');
  expect(server.sentTo(`GET ${API}/pending`)).toHaveLength(2);
});

it('묻는 창에서 그만두면 발행하지 않는다', async () => {
  answerWith('confirm', false);
  const { root, server } = await openList();

  await pressNamed(root, '자동 완성만 한꺼번에 발행');

  expect(server.requests.every((sent) => sent.method === 'GET')).toBe(true);
});

it('인터넷이 끊기면 그렇다고 알린다', async () => {
  const { root } = await openList((s) => s.on(`GET ${API}/pending`, () => cut));

  expect(textOf(root, '[data-ps-status]')).toBe('서버에 닿지 못했습니다. 인터넷 연결을 확인해 주세요.');
});

it('주문에서 넘어오면 그 줄을 짚어 보인다', async () => {
  const { root } = await openList(undefined, '102');

  expect(Array.from(root.querySelectorAll('.foms-ps__focus'), (row) => row.getAttribute('data-ps-order'))).toEqual(['102']);
  expect(need<HTMLInputElement>(root, '[data-ps-search]').value).toBe('');
});

it('넘어온 주문이 목록에 없으면 그 번호로 찾아 준다', async () => {
  const { root } = await openList(undefined, '999');

  expect(need<HTMLInputElement>(root, '[data-ps-search]').value).toBe('#999');
  expect(textOf(root, '[data-ps-search-count]')).toBe('0건 찾음');
});

it('초안을 만드는 동안에는 단추를 또 누를 수 없다', async () => {
  const late = delayed();
  const { root, server } = await openList((s) => s.on(`POST ${API}/orders/101/draft`, () => late.reply));

  await press(root, '[data-ps-order="101"] button');
  await press(root, '[data-ps-order="101"] button');

  expect(server.sentTo(`POST ${API}/orders/101/draft`)).toHaveLength(1);
});

it('짚은 줄까지 부드럽게 내려간다', async () => {
  const scrolled: unknown[] = [];
  const real = Element.prototype.scrollIntoView;
  Element.prototype.scrollIntoView = (how) => { scrolled.push(how); };
  onTestFinished(() => { Element.prototype.scrollIntoView = real; });

  await openList(undefined, '102');

  expect(scrolled).toEqual([{ behavior: 'smooth', block: 'center' }]);
});

it('옵션을 채울 주문은 출고일이 없으면 줄표로 보이고 채우는 화면으로 잇는다', async () => {
  const order = { order_id: 104, org_name: '시험협력사', customer_name: '시험손님라', stage: '도면', confirmed: true, missing: 1, items: 2 };
  const { root } = await openList((s) => s.on(`GET ${API}/fill`, rows([{ ...order, date: '' }, { ...order, order_id: 105, date: '2026-12-20' }])));

  expect(need(root, '[data-ps-fill]').hidden).toBe(false);
  expect(textsOf(root, '[data-ps-fill-list] tbody tr:first-child td').slice(0, 5)).toEqual(['-', '시험협력사', '시험손님라', '도면 · 도면 확정됨', '1 / 2개']);
  expect(textsOf(root, '[data-ps-fill-list] tbody tr:last-child td')[0]).toBe('2026-12-20');
  expect(root.querySelector('[data-ps-fill-list] a')?.getAttribute('href')).toBe('/erp/statements/orders/104/options');
});
