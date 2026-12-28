/** 영업 수수료 탭의 도면 판과 거래구분 합계: 열기 · 넘기기 · 닫기 · 저장 뒤 숫자 맞추기를 옛 스크립트와 견준다. */

import { expect, it, vi } from 'vitest';
import { need, settled } from '../support/screen';
import { delayed, type Server } from '../support/server';
import {
  bad, basis, change, enter, expectSame, good, inputOf, keep, LIST, PUT, RATE, ROW, ROWS, savedRow,
} from './support';

const SHEETS = [
  { view_url: '/f/a.png', download_url: '/d/a', filename: 'a.PNG', key: 'a' },
  { view_url: '/f/b.pdf', filename: '<b>.pdf', key: 'b' },
  { view_url: '/f/c', is_image: true },
];
const PLAN = [
  { ...ROW, drawings: SHEETS },
  { ...ROW, order_id: 102, customer_name: '', product_summary: '', construction_date: null, deal_type: 'MANUAL', state: 'WAIT_RATE', rate_bp: null, commission: null, drawings: [] },
  { ...ROW, order_id: 103, deal_type: 'MANUAL', state: 'WAIT_RATE', rate_bp: null, commission: null, drawings: [{ view_url: '/f/d' }] },
  { ...ROW, order_id: 104, deal_type: 'HAUD', state: 'FORECAST', commission: 7000, drawings: undefined },
  { ...ROW, order_id: 105, state: 'WAIT_COST', install_cost: null, rate_bp: null, commission: null },
  { ...ROW, order_id: 106, deal_type: 'MANUAL', state: 'WAIT_RATE', rate_bp: null, commission: null },
];
const setup = (server: Server): void => { server.on(ROWS, () => good({ rows: PLAN })); };

async function click(root: HTMLElement, selector: string): Promise<void> {
  need(root, selector).click();
  await settled();
  keep(root);
}
const open = (root: HTMLElement, id = 101): Promise<void> => click(root, `[data-settlement-cm-peek-open="${id}"]`);
const peek = (root: HTMLElement, name: string): Promise<void> => click(root, `[data-settlement-cm-peek-${name}]`);
const sheet = (root: HTMLElement, at: number): Promise<void> => click(root, `[data-settlement-cm-peek-sheet="${at}"]`);
const rateBox = (root: HTMLElement): HTMLInputElement =>
  need<HTMLInputElement>(root, '[data-settlement-cm-peek-rate-input]');

it('도면 판을 열고 장을 넘기고 닫는다', () => expectSame(async (root) => {
  await open(root);
  await sheet(root, 1);
  await sheet(root, 2);
  await sheet(root, 0);
  await peek(root, 'close');
  await peek(root, 'next');
  await open(root, 104 - 1);
}, { setup }));

it('이전 · 다음 요율 정할 주문으로 넘어간다. 도면이 없는 줄도 연다', () => expectSame(async (root) => {
  await open(root);
  for (let turn = 0; turn < 4; turn += 1) await peek(root, 'next');
  for (let turn = 0; turn < 6; turn += 1) await peek(root, 'prev');
}, { setup }));

it('크게: 큰 창 도구가 있으면 그것으로, 없으면 새 창으로 연다', async () => {
  for (const viewer of [undefined, {}, 'viewer']) {
    const opened: unknown[][] = [];
    vi.stubGlobal('GlobalImageViewer', viewer === 'viewer' ? { open: (...args: unknown[]) => opened.push(args) } : viewer);
    await expectSame(async (root) => {
      await open(root);
      await peek(root, 'big');
      await sheet(root, 1);
      await peek(root, 'big');
      await sheet(root, 0);
      await click(root, 'img.s-cm-peek-img');
      await open(root, 106);
      await peek(root, 'big');
    }, { setup });
    if (viewer === 'viewer') {
      expect(opened).toHaveLength(8);
      expect(opened.slice(4)).toEqual(opened.slice(0, 4));
    }
  }
});

it('판에서 친 요율은 표 칸으로 옮겨 저장하고, Enter 는 다음 주문으로 넘어간다', async () => {
  const sent = await expectSame(async (root, server) => {
    server.on(PUT(103), () => savedRow(103, { rate_override_bp: 400, rate_bp: 400, state: 'DONE', commission: 48000 }));
    server.on(PUT(106), () => savedRow(106, { rate_override_bp: 500, rate_bp: 500, state: 'DONE', commission: 60000 }));
    await open(root, 103);
    await change(root, rateBox(root), '');
    await enter(root, rateBox(root), '4', { isComposing: true });
    await enter(root, rateBox(root), '4');
    await change(root, rateBox(root), '5');
    await enter(root, rateBox(root), '5');
  }, { setup: (server) => {
    server.on(ROWS, () => good({ rows: PLAN.map((row) => (row.order_id === 106 ? { ...row, drawings: [] } : row)) }));
  } });
  expect(sent.filter((each) => each.method === 'PUT').map((each) => each.path.split('/').pop())).toEqual(['103', '106']);
});

it('저장한 답에 도면이 없어도 앞 값이 남고, 판과 합계의 숫자가 맞춰진다', () => expectSame(async (root, server) => {
  const slow = delayed();
  server.on(PUT(101), () => slow.reply);
  await open(root);
  await sheet(root, 1);
  await change(root, inputOf(root, 101), '1000');
  slow.send(savedRow(101, { install_cost: 1000, commission: 99000, shipping_price: 2000000 }));
  await settled();
  keep(root);
  await open(root);
}, { setup }));

it('저장이 거절되거나 겹칠 때의 판', async () => {
  for (const reply of [bad(400, '너무 커요.'), bad(409, '겹침', { current: { ...ROW, install_cost: 777, input_version: 9 } })]) {
    await expectSame(async (root, server) => {
      server.on(PUT(103), () => reply);
      await open(root, 103);
      await change(root, rateBox(root), '4');
    }, { setup });
  }
});

it('치는 중인 요율 칸은 다시 그리지 않는다', () => expectSame(async (root, server) => {
  const slow = delayed();
  server.on(PUT(103), () => slow.reply);
  await open(root, 103);
  await change(root, inputOf(root, 103), '1000');
  rateBox(root).focus();
  rateBox(root).value = '6';
  slow.send(savedRow(103, { install_cost: 1000 }));
}, { setup }));

it('실측일 기준에서는 요율 칸이 없고, 연 주문이 표에서 빠지면 닫는다', () => expectSame(async (root, server) => {
  await open(root, 103);
  await basis(root, 'measurement');
  server.on(ROWS, () => good({ rows: [LIST[0]] }));
  await basis(root, 'completion');
  await open(root);
  await basis(root, 'measurement');
  server.on(ROWS, () => good({ rows: [] }));
  await basis(root, 'completion');
}, { setup }));

it('요율 칸은 거래구분이 직접일 때만 바꿀 수 있다', () => expectSame(async (root, server) => {
  server.on(PUT(103), () => savedRow(103, { rate_override_bp: 400 }));
  await change(root, inputOf(root, 103, RATE), '4');
  await open(root, 103);
  await open(root);
}, { setup }));
