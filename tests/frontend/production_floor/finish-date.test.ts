/** 날짜로 나눈 주문에서 그날 몫만 제작 완료하는 일이 옛것과 같은지 본다. */
import { describe, expect, it } from 'vitest';
import { need } from '../support/screen';
import { modalText, press } from './board-parts-scene';
import { both, finButton, finished, inspected, inspector, mine, only, openDone, photos } from './finish-scene';
import { type Answer, ok, refuse, sentOf, type Step, together, wait } from './home-screen';
import { alertsOf, hangOnce, keysOf, SLOW } from './lost-answer';

const LOST = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
const URL = '/api/orders/3/production/date-done';
const offer = { date: '2026-12-16', run: '12/16 제작 완료' };
const ask = (more: object = {}): Step[] => [finished('3/1', { 'pp-finish': { ...offer, ...more }, 'pp-gday': '2026-12-16' }), press('3/1', 'finish'), wait(1000)];
const reloaded = (log: unknown[][]): boolean => log.some((one) => JSON.stringify(one).includes('reload'));

describe('날짜 몫의 제작 완료', () => {
  it('카드에서 누르면 그날 제품만 묻고, 저장하면 화면을 다시 받는다', async () => {
    const seen = await inspector([ok({})], [...ask(), only]);
    expect(modalText()).toContain('12/16 제품');
    expect(sentOf(seen)).toEqual([['POST', URL, { date: '2026-12-16', done: true }]]);
    expect(reloaded(seen.log)).toBe(true);
  });

  it('서버가 준 글이 있으면 그 글로 묻고, 단추 글이 없으면 날짜로 짓는다', async () => {
    await inspector([], ask({ message: '오늘 나갈 제품이에요.', run: '' }));
    expect(modalText()).toContain('오늘 나갈 제품이에요.');
    expect(need(document, '[data-pp-modal-run]').textContent).toBe('12/16 제작 완료');
    await inspector([], ask({ date: '모르는 날' }));
    expect(modalText()).toContain('모르는 날 제품');
  });

  it.each<[string, Answer, string]>([
    ['거절', refuse('이미 완료한 날이에요.'), '이미 완료한 날이에요.'],
    ['다른 꼴의 거절', [400, { success: false, message: '날짜가 없어요.' }], '날짜가 없어요.'],
    ['까닭 없는 답', [200, { success: false }], LOST],
    ['빈 답', [200, null], LOST],
    ['끊긴 연결', 'cut', LOST],
  ])('%s이면 창에 까닭을 보이고 다시 누를 수 있다', async (_name, answer, text) => {
    const seen = await inspector([answer, ok({})], [...ask(), only, only]);
    expect(sentOf(seen)).toHaveLength(2);
    expect(reloaded(seen.log)).toBe(true);
    expect(seen.shots[seen.shots.length - 2]?.[1].html).toContain(text);
  });

  it('끊긴 뒤 다시 누르면 같은 열쇠로 보내고, 거절을 받았으면 다른 열쇠로 보낸다', async () => {
    const [first, again, next] = keysOf(await inspector(['cut', refuse('보류 중이에요.'), ok({})], [...ask(), only, only, only]));
    expect(first).toMatch(/\S/);
    expect(again).toBe(first);
    expect(next).not.toBe(first);
  });

  it('20초 동안 답이 없으면 끊고 다시 누르게 한다', async () => {
    const seen = await inspector([ok({})], [...ask(), only, wait(20_000), only], { before: hangOnce });
    expect(seen.shots[seen.shots.length - 2]?.[1].html).toContain(SLOW);
    expect(sentOf(seen)).toHaveLength(2);
    expect(reloaded(seen.log)).toBe(true);
  });

  it('이미 다음 단계로 넘어간 주문이면 까닭을 보이고 화면을 다시 받는다', async () => {
    const seen = await inspector([[409, { success: false, data: { code: 'INVALID_STAGE' }, error: '생산 단계 주문이 아니에요.' }]], [...ask(), only]);
    expect(alertsOf(seen)).toEqual(['생산 단계 주문이 아니에요.']);
    expect(reloaded(seen.log)).toBe(true);
  });

  it('두 번 잇달아 눌러도 한 번만 보낸다', async () => {
    const seen = await inspector([ok({})], [...ask(), together(only, only)]);
    expect(sentOf(seen)).toHaveLength(1);
  });

  it('막 바뀐 창은 잠겨 있어 누름을 받지 않는다', async () => {
    const seen = await inspector([], [mine('3/1'), ...ask().slice(0, 2), () => { need(document, '[data-pp-modal-run]').setAttribute('aria-disabled', 'true'); }, only]);
    expect(sentOf(seen)).toEqual([]);
  });

  it('그날의 마지막 검수가 끝나면 이어서 묻고, 카드에도 단추를 둔다', async () => {
    const seen = await inspector([photos, inspected('3/1', { date_ready: { order_id: 3, date: '2026-12-17' } }), ok({})], [mine('3/1'), ...openDone('3/1'), both, wait(1000), only]);
    expect(finButton('3/1')).toBe('12/17 제작 완료');
    expect(sentOf(seen).pop()).toEqual(['POST', URL, expect.objectContaining({ date: '2026-12-17' })]);
  });

  it('주문 전체를 끝낼 수 있으면 날짜 몫보다 먼저다', async () => {
    const ready = { order_ready: true, date_ready: { date: '2026-12-17' } };
    const seen = await inspector([photos, inspected('3/1', ready), ok({ final: true })], [mine('3/1'), ...openDone('3/1'), both, wait(1000)]);
    expect(sentOf(seen).pop()).toEqual(['POST', '/api/orders/3/production/complete', {}]);
  });
});
