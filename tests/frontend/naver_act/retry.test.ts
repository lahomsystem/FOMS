/** 실패한 집 하나를 다시 보내는 단추. */

import { expect, it } from 'vitest';
import { failedRow, REFUSALS, RETRY, state, stillFailed, strip } from './parts';
import { asksOf, HOME, ok, type Reply, same, STATE } from './twin';

const ONE = `POST ${HOME}12/fulfillment`;

async function press(answers: Reply | Reply[]): Promise<string[]> {
  return same({ html: strip(), answers: { [ONE]: ok({}), [STATE]: answers } }, async (side) => {
    await side.click(RETRY);
    await side.wait(3000);
    await side.wait(60000);
  });
}

it('묻고 나서 그 집만 한 번 보낸다', async () => {
  const seen = await press(state({ day_rows: [{ link_id: 12, state: 'sent', sent_at: '12:01' }] }));
  expect(seen[0]).toContain('물음 이 집을 다시 발송처리합니다.');
  expect(asksOf(seen, ONE)).toEqual([`요청 0 ${ONE} {"action":"dispatch"} {"Content-Type":"application/json"} same-origin`]);
  expect(asksOf(seen, STATE)).toHaveLength(1);
});

it('묻는 창에서 그만두면 보내지 않는다', async () => {
  expect(await same({ html: strip(), confirms: [false] }, (side) => side.click(RETRY))).toHaveLength(1);
});

it('번호가 없는 단추는 묻지도 않는다', async () => {
  const html = strip().replace('dispatch-retry="12"', 'dispatch-retry=""');
  expect(await same({ html }, (side) => side.click(RETRY))).toEqual([]);
});

it('번호는 주소에 맞게 바꿔 보낸다', async () => {
  const html = strip().replace('dispatch-retry="12"', 'dispatch-retry="1/2"');
  const route = `POST ${HOME}1%2F2/fulfillment`;
  const seen = await same({ html, answers: { [route]: ok({}), [STATE]: state() } }, (side) => side.click(RETRY));
  expect(asksOf(seen, route)).toHaveLength(1);
});

it.each(REFUSALS)('못 보내면 까닭을 알리고 단추를 다시 연다: %s', async (_name, reply) => {
  const seen = await same({ html: strip(), answers: { [ONE]: reply } }, async (side) => {
    await side.click(RETRY);
    await side.click(RETRY);
    await side.wait(6000);
  });
  expect(asksOf(seen, ONE)).toHaveLength(2);
  expect(asksOf(seen, STATE)).toHaveLength(0);
});

it.each<[string, Reply[], number]>([
  ['보냈으면 끝낸다', [stillFailed('까닭 하나'), state({ day_rows: [{ link_id: 12, state: 'sent' }] })], 2],
  ['목록에서 사라졌으면 끝낸다', [stillFailed('까닭 하나'), state()], 2],
  ['까닭이 바뀌면 끝낸다', [stillFailed('까닭 하나'), stillFailed('까닭 하나'), stillFailed('까닭 둘')], 3],
  ['없던 까닭이 생기면 끝낸다', [stillFailed(null), stillFailed(null), stillFailed('까닭 하나')], 3],
  ['까닭이 그대로면 네 번 더 보고 멈춘다', [stillFailed('까닭 하나')], 5],
  ['못 읽으면 스무 번까지 묻는다', ['cut'], 20],
  ['처음 읽은 것이 스무 번째여도 멈춘다', [...Array.from({ length: 19 }, (): Reply => 'cut'), stillFailed('까닭 하나')], 20],
  ['다른 집을 계속 보내고 있으면 스무 번까지 본다', Array.from({ length: 20 }, (_, sent) => stillFailed('까닭 하나', sent)), 20],
])('%s', async (_name, answers, times) => {
  expect(asksOf(await press(answers), STATE)).toHaveLength(times);
});

it('또 실패한 집은 새로 그린 단추로 다시 보낸다', async () => {
  const seen = await same({ html: strip(), answers: { [ONE]: ok({}), [STATE]: state({ failed: 1, day_rows: [failedRow('까닭 하나')] }) } }, async (side) => {
    await side.click(RETRY);
    await side.click(RETRY);
  });
  expect(asksOf(seen, ONE)).toHaveLength(2);
});
