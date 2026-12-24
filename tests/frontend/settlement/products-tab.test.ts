import { expect, it } from 'vitest';
import { isShown, setShell, settled, textOf } from '../support/screen';
import { delayed, page } from '../support/server';
import { openProducts, PRODUCTS, productsReply, sales } from './products-screen';

const FAMILIES = '[data-products-families]';
const FEBRUARY = { date_from: '2026-02-01', date_to: '2026-02-28' };
const JANUARY = { date_from: '2026-01-01', date_to: '2026-01-31' };
const rangeOf = (query: typeof FEBRUARY): string => `${query.date_from}..${query.date_to}`;

it.each([
  ['집계가 늦게 와도', productsReply({ LATE: sales(1000) })],
  ['실패가 늦게 와도', page(500)],
])('앞서 고른 기간의 %s 나중에 고른 기간의 집계를 덮지 않는다', async (_what, lateAnswer) => {
  const { shell, server } = await openProducts();
  const late = delayed();
  server.on(PRODUCTS, (sent) => (
    sent.query.date_from === FEBRUARY.date_from ? late.reply : productsReply({ NEW: sales(1000) })
  ));
  setShell(shell, { range: rangeOf(FEBRUARY) });
  await settled();
  setShell(shell, { range: rangeOf(JANUARY) });
  await settled();

  late.send(lateAnswer);
  await settled();

  expect(textOf(shell, FAMILIES)).toContain('시험제품 NEW');
  expect(textOf(shell, FAMILIES)).not.toContain('시험제품 LATE');
  expect(isShown(shell, FAMILIES)).toBe(true);
  expect(isShown(shell, '[data-products-error]')).toBe(false);
});

it('아직 열지 않은 탭은 기간이 바뀌어도 받지 않고, 처음 열 때 지금 기간으로 한 번 받는다', async () => {
  const { shell, server } = await openProducts({ tab: 'summary' });
  setShell(shell, { range: rangeOf(FEBRUARY) });
  await settled();
  expect(server.requests).toHaveLength(0);

  setShell(shell, { tab: 'products' });
  await settled();
  expect(server.requests.map((sent) => sent.query)).toEqual([FEBRUARY]);
});

it('한 번 연 탭은 다른 탭을 보는 동안에도 바뀐 기간으로 받아 두고, 돌아올 때는 다시 받지 않는다', async () => {
  const { shell, server } = await openProducts();
  setShell(shell, { tab: 'summary' });
  await settled();
  server.on(PRODUCTS, () => productsReply({ NEW: sales(1000) }));
  setShell(shell, { range: rangeOf(FEBRUARY) });
  await settled();
  expect(server.requests.slice(1).map((sent) => sent.query)).toEqual([FEBRUARY]);

  setShell(shell, { tab: 'products' });
  await settled();
  expect(server.requests).toHaveLength(2);
  expect(textOf(shell, FAMILIES)).toContain('시험제품 NEW');
});
