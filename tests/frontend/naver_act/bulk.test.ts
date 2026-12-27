/** 한꺼번에 발송하는 단추. */

import { describe, expect, it } from 'vitest';
import { REFUSALS, RETRY, RUN, state, strip } from './parts';
import { asksOf, ok, type Reply, same, SEND, STATE } from './twin';

const QUEUED = ok({ queued: 3, total: 3, limit: 50 });

/** 단추를 누르고 1분 넘게 지켜본다. */
async function press(answers: Reply | Reply[], queued: Reply = QUEUED): Promise<string[]> {
  return same({ html: strip(), answers: { [SEND]: queued, [STATE]: answers } }, async (side) => {
    await side.click(RUN);
    await side.wait(3000);
    await side.wait(12000);
    await side.wait(60000);
  });
}

describe('보내기', () => {
  it('묻고 나서 한 번만 보낸다', async () => {
    const seen = await press(state({ state: 'done', sent: 3, count: 0, eligible: 0, last_sent_time: '12:01' }));
    expect(seen[0]).toContain('물음 오늘 실측한 네이버 건 3집을');
    expect(asksOf(seen, SEND)).toEqual([`요청 0 ${SEND} {} {"Content-Type":"application/json"} same-origin`]);
    expect(asksOf(seen, STATE)).toHaveLength(1);
  });

  it('묻는 창에서 그만두면 아무것도 보내지 않는다', async () => {
    const seen = await same({ html: strip(), confirms: [false] }, (side) => side.click(RUN));
    expect(seen).toHaveLength(1);
  });

  it('그림을 눌러도 보내고, 잠긴 단추와 다른 곳은 눌러도 보내지 않는다', async () => {
    const seen = await same({ html: strip(), answers: { [SEND]: QUEUED, [STATE]: state() } }, async (side) => {
      await side.click('summary');
      await side.click(`${RUN} i`);
      await side.click(RUN);
    });
    expect(asksOf(seen, SEND)).toHaveLength(1);
  });

  it.each([RUN, RETRY])('잠긴 단추 안의 그림을 눌러도 묻지 않는다: %s', async (button) => {
    const html = strip().replace('이 집 다시 보내기', '<i></i>').replace(/<button /g, '<button disabled ');
    expect(await same({ html }, (side) => side.click(`${button} i`))).toEqual([]);
  });

  it('집 수가 적혀 있지 않으면 0집이라고 묻는다', async () => {
    const seen = await same({ html: strip(''), confirms: [false] }, (side) => side.click(RUN));
    expect(seen[0]).toContain(' 0집을');
  });

  it('글을 적을 자리가 없으면 알림 창을 띄운다', async () => {
    const html = strip(undefined, '');
    const seen = await same({ html, answers: { [SEND]: QUEUED, [STATE]: state({ eligible: 0 }) } }, (side) => side.click(RUN));
    expect(seen.filter((line) => line.startsWith('알림'))).toHaveLength(3);
  });

  it.each<[string, Reply]>([
    ['많아서 나머지를 남김', ok({ queued: 50, total: 60, limit: 50, truncated: true })],
    ['요청하지 못한 집이 있음', ok({ queued: 2, total: 3, limit: 50, failed: 1 })],
    ['둘 다', ok({ queued: 49, total: 60, limit: 50, truncated: true, failed: 1 })],
    ['답이 비었음', { body: { success: true } }],
  ])('요청한 결과를 알린다: %s', async (_name, queued) => {
    const seen = await press([state(), state({ eligible: 0 })], queued);
    expect(asksOf(seen, STATE)).toHaveLength(2);
  });

  it.each(REFUSALS)('못 보내면 까닭을 알리고 단추를 다시 연다: %s', async (_name, reply) => {
    const seen = await same({ html: strip(), answers: { [SEND]: reply } }, async (side) => {
      await side.click(RUN);
      await side.click(RUN);
      await side.wait(6000);
    });
    expect(asksOf(seen, SEND)).toHaveLength(2);
    expect(asksOf(seen, STATE)).toHaveLength(0);
  });
});

describe('지켜보기', () => {
  it('3초마다 묻다가 보낼 집이 없으면 멈춘다', async () => {
    const seen = await press([state({ sent: 0 }), state({ sent: 1 }), state({ sent: 2, eligible: 0 })]);
    expect(asksOf(seen, STATE).map((line) => line.split(' ')[1])).toEqual(['0', '3000', '6000']);
  });

  it.each<[string, Reply, number]>([
    ['그대로여도 실패가 없으면 스무 번까지 본다', state(), 20],
    ['실패가 있고 네 번 그대로면 멈춘다', state({ failed: 1 }), 5],
    ['물을 때마다 못 읽으면 스무 번에서 멈춘다', 'cut', 20],
    ['거절도 못 읽은 것으로 본다', { status: 403, body: { success: false, data: { eligible: 0 } } }, 20],
    ['빈 답도 못 읽은 것으로 본다', { body: { success: true } }, 20],
    ['없는 답도 못 읽은 것으로 본다', { body: null }, 20],
    ['줄이 없는 답도 읽는다', state({ day_rows: null, eligible: 0 }), 1],
  ])('%s', async (_name, reply, times) => {
    expect(asksOf(await press(reply), STATE)).toHaveLength(times);
  });

  it('수가 바뀌면 처음부터 다시 세고, 못 읽은 것은 세지 않는다', async () => {
    const [a, b] = [state({ failed: 1, sent: 1 }), state({ failed: 1, sent: 2 })];
    expect(asksOf(await press([a, a, a, a, b, 'cut', b, b, 'cut', b, b]), STATE)).toHaveLength(11);
  });

  it('보낸 수가 같아도 실패한 수가 바뀌면 처음부터 다시 센다', async () => {
    const [a, b] = [state({ failed: 1 }), state({ failed: 2 })];
    expect(asksOf(await press([a, a, a, b, b, b, b, b]), STATE)).toHaveLength(8);
  });

  it('스무 번째에 끝나면 다 됐다고 알린다', async () => {
    const waiting = Array.from({ length: 19 }, () => state());
    expect(asksOf(await press([...waiting, state({ eligible: 0, sent: 3, count: 0 })]), STATE)).toHaveLength(20);
  });

  it.each<[string, object]>([
    ['다 보냄', { state: 'done', sent: 3, count: 0, eligible: 0 }],
    ['막힌 집이 남음', { sent: 2, count: 1, eligible: 0 }],
    ['실패한 집이 남음', { sent: 2, count: 1, failed: 1, eligible: 1 }],
  ])('끝나면 결과를 알리고 단추를 맞춘다: %s', async (_name, values) => {
    await press(state(values));
  });

  it('멈춘 뒤 남은 집을 다시 보낸다', async () => {
    const seen = await same({ html: strip(), answers: { [SEND]: QUEUED, [STATE]: state({ failed: 1, eligible: 1 }) } }, async (side) => {
      await side.click(RUN);
      await side.wait(15000);
      await side.click(RUN);
    });
    expect(asksOf(seen, SEND)).toHaveLength(2);
    expect(seen.filter((line) => line.startsWith('물음'))[1]).toContain(' 1집을');
  });

  it.each<[string, object]>([
    ['보냄', { state: 'sent', sent_at: '2026-09-15 12:01' }],
    ['판매자센터에서 보냄', { state: 'sent', sent_at: '2026-09-15 12:01', sent_by_naver: true }],
    ['빼고 보냄', { state: 'sent', sent_at: '2026-09-15 12:01', claim_excluded: 2 }],
    ['때를 모르고 빼고 보냄', { state: 'sent', claim_excluded: 2 }],
    ['때를 모르고 보냄', { state: 'sent', sent_at: null }],
    ['실패', { state: 'failed', failure_reason: '<b>네이버</b> 오류' }],
    ['까닭 모르는 실패', { state: 'failed', eligible: true }],
    ['보낼 수 있음', { state: 'ready', eligible: true }],
    ['빼고 보낼 수 있음', { state: 'ready', eligible: true, claim_excluded: 1 }],
    ['보낼 수 없음', { state: 'blocked', reason: '발주확인을 먼저 하세요.' }],
    ['까닭 모르고 보낼 수 없음', { state: 'blocked' }],
    ['다시 결제한 집으로 보냄', { state: 'superseded', superseded_by: 'N-2', reason: '이미 보냈습니다.' }],
  ])('발송 칸을 고쳐 적는다: %s', async (_name, values) => {
    await press(state({ eligible: 0, day_rows: [{ link_id: 11, ...values }, { link_id: 99, state: 'sent' }] }));
  });
});
