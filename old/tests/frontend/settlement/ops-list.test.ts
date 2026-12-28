import { expect, it } from 'vitest';
import type { Row } from '../../../frontend/settlement/ops/model';
import { isShown, need, press, setShell, settled, textOf, textsOf } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Server } from '../support/server';
import { LIST, openOps, row } from './ops-screen';

const chip = (group: string, value: string): string =>
  `[data-settlement-ops-filter="${group}"] [data-settlement-ops-value="${value}"]`;
const BAR = '[data-settlement-ops-bucket="lt30"]';
const EVERYTHING = { period: 'all', settlement: 'all', channel: 'all', aging: '', page: '1' };

const lastQuery = (server: Server) => server.sentTo(LIST).slice(-1)[0]?.query;
const names = (...list: string[]) => json({
  success: true, data: { rows: list.map((customer_name, index) => row({ order_id: index + 1, customer_name })) },
});

/** 표 머리의 이름으로 칸을 찾는다. */
function cell(shell: HTMLElement, id: number, head: string): HTMLElement {
  const index = textsOf(shell, '[data-settlement-ops-gridwrap] th').indexOf(head);
  return need(shell, `[data-settlement-ops-row="${id}"] > :nth-child(${index + 1})`);
}

it('칩을 바꾸면 골라 둔 경과일 구간을 풀고 1쪽부터 받는다', async () => {
  const { shell, server } = await openOps();
  await press(shell, BAR);
  await press(shell, '[data-settlement-ops-page="2"]');
  expect(lastQuery(server)).toEqual({ ...EVERYTHING, aging: 'lt30', page: '2' });

  await press(shell, chip('settlement', 'pending'));
  expect(lastQuery(server)).toEqual({ ...EVERYTHING, settlement: 'pending' });

  await press(shell, chip('channel', '일반'));
  expect(lastQuery(server)).toEqual({ ...EVERYTHING, settlement: 'pending', channel: '일반' });
});

it('경과일 막대를 누르면 그 구간을 1쪽부터 받고, 다시 누르면 푼다', async () => {
  const { shell, server } = await openOps();
  await press(shell, '[data-settlement-ops-page="2"]');

  await press(shell, BAR);
  expect(lastQuery(server)).toEqual({ ...EVERYTHING, aging: 'lt30' });

  await press(shell, BAR);
  expect(lastQuery(server)).toEqual(EVERYTHING);
});

it('기간을 바꾸면 고른 조건은 두고 새 기간의 1쪽부터 받는다', async () => {
  const { shell, server } = await openOps({ range: '2026-03-01..2026-03-31' });
  await press(shell, chip('settlement', 'pending'));
  await press(shell, '[data-settlement-ops-page="2"]');

  setShell(shell, { range: '2026-02-01..2026-02-28' });
  await settled();

  expect(lastQuery(server))
    .toEqual({ ...EVERYTHING, settlement: 'pending', date_from: '2026-02-01', date_to: '2026-02-28' });
});

it('아직 열지 않은 탭은 기간이 바뀌어도 받지 않고, 처음 열 때 지금 기간으로 한 번 받는다', async () => {
  const { shell, server } = await openOps({ tab: 'overview' });
  setShell(shell, { range: '2026-02-01..2026-02-28' });
  await settled();
  expect(server.sentTo(LIST)).toHaveLength(0);

  setShell(shell, { tab: 'ops' });
  await settled();
  expect(server.sentTo(LIST).map((sent) => sent.query))
    .toEqual([{ ...EVERYTHING, date_from: '2026-02-01', date_to: '2026-02-28' }]);
});

it.each([
  ['목록이 늦게 와도', names('늦은손님')],
  ['실패가 늦게 와도', page(500)],
])('앞서 보낸 요청의 %s 나중에 고른 조건의 목록을 덮지 않는다', async (_what, lateAnswer) => {
  const { shell, server } = await openOps();
  const late = delayed();
  server.on(LIST, (sent) => (sent.query.settlement === 'pending' ? late.reply : names('새손님')));
  await press(shell, chip('settlement', 'pending'));
  await press(shell, chip('settlement', 'issued'));

  late.send(lateAnswer);
  await settled();

  expect(textOf(shell, '[data-settlement-ops-rows]')).toContain('새손님');
  expect(textOf(shell, '[data-settlement-ops-rows]')).not.toContain('늦은손님');
  expect(isShown(shell, '[data-settlement-ops-gridwrap]')).toBe(true);
  expect(isShown(shell, '[data-settlement-ops-error]')).toBe(false);
});

it.each([
  ['볼 권한이 없으면', json({ success: false, error: '권한 없음' }, 403), '이 목록을 볼 권한이 없습니다. 관리자에게 권한을 요청하세요.'],
  ['서버가 까닭을 적어 보내면', json({ success: false, error: '기간이 너무 깁니다.' }, 400), '기간이 너무 깁니다.'],
  ['로그인 화면이 대신 오면', page(200), '서버 응답 오류 (HTTP 200)'],
  ['서버 오류 화면이 오면', page(502), '서버 응답 오류 (HTTP 502)'],
  ['인터넷이 끊기면', cut, '정산 서버에 연결하지 못했습니다. 네트워크를 확인한 뒤 다시 시도하세요.'],
])('목록을 받을 때 %s 그에 맞는 글을 보이고, 다시 시도하면 목록이 나온다', async (_when, answer, detail) => {
  const { shell, server } = await openOps({ tab: 'summary' });
  server.on(LIST, () => answer);
  setShell(shell, { tab: 'ops' });
  await settled();
  expect(isShown(shell, '[data-settlement-ops-error]')).toBe(true);
  expect(textOf(shell, '[data-settlement-ops-error-detail]')).toBe(detail);

  server.on(LIST, () => names('새손님'));
  await press(shell, '[data-settlement-ops-retry]');
  expect(isShown(shell, '[data-settlement-ops-error]')).toBe(false);
  expect(textOf(shell, '[data-settlement-ops-rows]')).toContain('새손님');
});

it('모르는 금액은 줄표로, 0 원은 0 으로 적는다', async () => {
  const unknown = row({ order_id: 1, shipping_price: null, deposit: null, deposit_confirmed: false, balance: null });
  const zero = row({ order_id: 2, shipping_price: 0, deposit: 0, deposit_confirmed: false, balance: 0 });
  const { shell } = await openOps({ data: { rows: [unknown, zero] } });

  const amounts = (id: number) => ['출고가', '예약금', '잔금'].map((head) => cell(shell, id, head).textContent);
  expect(amounts(1)).toEqual(['—', '—미확인', '—']);
  expect(amounts(2)).toEqual(['0', '0미확인', '0']);
});

it('네이버 정산액이 출고가와 다르거나 출고가를 모르면 눈에 띄게 한다', async () => {
  const naver = (order_id: number, shipping_price: number | null, amount: number | null): Row => row({
    order_id, shipping_price, naver_settlement: { status: 'SETTLED', pay_settle_amount: amount },
  });
  const rows = [naver(1, 500000, 500000), naver(2, 500000, 480000), naver(3, null, 480000), naver(4, 500000, null), naver(5, 0, 0)];
  const { shell } = await openOps({ data: { rows } });

  const seen = rows.map(({ order_id }) => {
    const line = cell(shell, Number(order_id), '네이버 정산').querySelector<HTMLElement>('.s-ch-ops-nv-amt');
    return line && [line.textContent, line.classList.contains('s-ops-naver--diff'), line.title];
  });
  const differs = '정산액과 출고가가 다릅니다';
  expect(seen).toEqual([
    ['정산 ₩500,000 · 출고가 ₩500,000', false, ''],
    ['정산 ₩480,000 · 출고가 ₩500,000', true, differs],
    ['정산 ₩480,000 · 출고가 —', true, differs],
    null,
    ['정산 ₩0 · 출고가 ₩0', false, ''],
  ]);
});
