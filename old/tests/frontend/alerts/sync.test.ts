import { expect, test, vi } from 'vitest';
import { answer, cut, noted, ok, page, same, syncPair, type Before, type Player } from './push_old_and_new';

const KEY = 'foms.alertSync.lastResyncAt';
const nothing = (): void => {};
const waiting = (...items: unknown[]): Before => (player) => { player.answers.push(ok({ items })); };
const sent = (player: Player): number => noted(player, '보냄').length;
const at = (time: string): void => { vi.setSystemTime(new Date(`2026-12-16T${time}+09:00`)); };

async function ask(player: Player, reason?: string): Promise<void> {
  player.log.push(['돌려준 값', await page.FOMSAlertSync.resync(reason)]);
}

test('실리면 놓친 알림을 받아 하나씩 띄우고, 하나가 깨져도 나머지를 띄운다', async () => {
  const now = await same(syncPair, (player) => { player.log.push(window.sessionStorage.getItem(KEY)); }, waiting({ id: 1 }, '깨진 것', { id: 2 }));
  expect(noted(now, '확인창').map((line) => line[1])).toEqual([{ id: 1 }, '깨진 것', { id: 2 }]);
  expect(noted(now, 'warn 기록')).toHaveLength(1);
});

test.each<[string, Before]>([
  ['받을 사람이 아님', (player) => { player.target = '0'; }],
  ['싣는 줄에 표시가 없음', (player) => { player.target = null; }],
  ['확인창 스크립트가 없음', () => { delete page.FOMSDrawingAlert; }],
  ['확인창에 띄우는 함수가 없음', () => { page.FOMSDrawingAlert = {}; }],
])('묻지 않는다: %s', async (_, before) => {
  const now = await same(syncPair, (player) => ask(player, 'socket-connect'), before);
  expect(sent(now)).toBe(0);
  expect(noted(now, '돌려준 값')).toEqual([['돌려준 값', false]]);
});

test('30초 안에는 다시 묻지 않지만, 소켓이 다시 붙으면 바로 묻는다', async () => {
  const counts: number[] = [];
  await same(syncPair, async (player) => {
    player.answers.push(...Array(3).fill(ok({ items: [] })));
    for (const time of ['14:00:29.999', '14:00:30']) { at(time); await player.comeBack(); counts.push(sent(player)); }
    await player.comeBack('hidden');
    await ask(player, 'socket-connect');
    await ask(player);
    counts.push(sent(player));
    at('14:01:00');
    await ask(player);
    counts.push(sent(player));
  }, waiting());
  expect(counts.slice(4)).toEqual([1, 2, 3, 4]);
});

test.each([['다른 화면에서 방금 물음', String(Date.parse('2026-12-16T13:59:40+09:00')), 0], ['오래전', '5', 1], ['글자가 깨짐', '가나다', 1]])('브라우저에 남긴 때를 본다: %s', async (_, value, count) => {
  const now = await same(syncPair, nothing, (player) => { waiting()(player); window.sessionStorage.setItem(KEY, value); });
  expect(sent(now)).toBe(count);
});

test('브라우저에 못 남겨도 이 탭이 기억한다', async () => {
  const now = await same(syncPair, (player) => ask(player, 'visible'), (player) => {
    waiting()(player);
    const fail = (): never => { throw new Error('막힘'); };
    vi.stubGlobal('sessionStorage', { getItem: fail, setItem: fail, clear: () => {} });
  });
  expect(sent(now)).toBe(1);
});

test('묻는 동안에는 또 묻지 않는다', async () => {
  const now = await same(syncPair, async (player) => {
    let send = (_: Response): void => {};
    player.answers.push(() => new Promise<Response>((resolve) => { send = resolve; }));
    const first = page.FOMSAlertSync.resync('socket-connect');
    await ask(player, 'socket-connect');
    send(ok({ items: [] })() as Response);
    player.log.push(['돌려준 값', await first]);
  }, waiting());
  expect(noted(now, '돌려준 값').map((line) => line[1])).toEqual([false, true]);
});

test.each([
  ['실패 답', answer({ success: false, error: '안 됨' }), false],
  ['빈 몸', answer(null), false],
  ['글자 답', () => new Response('<html>'), false],
  ['끊김', cut, false],
  ['목록이 아님', ok({ items: 'x' }), false],
  ['목록이 없음', answer({ success: true }), true],
])('답이 이상할 때: %s', async (_, reply, result) => {
  const now = await same(syncPair, async (player) => {
    for (const [time, reason] of [['15:00:00', 'socket-connect'], ['16:00:00', undefined]] as const) {
      at(time);
      player.answers.push(reply);
      await ask(player, reason);
    }
    player.answers.push(ok({ items: [] }));
    await ask(player, 'socket-connect');
  }, waiting());
  expect(noted(now, '돌려준 값')[0]).toEqual(['돌려준 값', result]);
  expect(noted(now, '돌려준 값').pop()).toEqual(['돌려준 값', true]);
});

test('확인한 것을 다른 탭과 주고받는다', async () => {
  const ids = [7, '8', 0, '', null, undefined];
  const now = await same(syncPair, (player) => {
    for (const id of ids) {
      document.dispatchEvent(new CustomEvent('foms:alert-ack', { detail: { id } }));
      player.channel!.onmessage!({ data: { type: 'ack', id } });
    }
    document.dispatchEvent(new CustomEvent('foms:alert-ack'));
    for (const data of [null, { type: '다른 것', id: 1 }]) player.channel!.onmessage!({ data });
    page.FOMSDrawingAlert = { handle: () => {} };
    player.channel!.onmessage!({ data: { type: 'ack', id: 1 } });
  }, waiting());
  expect(noted(now, '다른 탭에 알림').map((line) => line[1])).toEqual(['7', '8', '0'].map((id) => ({ type: 'ack', id })));
  expect(noted(now, '창 닫음').map((line) => line[1])).toEqual(['7', '8', '0']);
});

test.each<[string, () => void]>([
  ['없는 브라우저', () => { page.BroadcastChannel = undefined; }],
  ['못 여는 브라우저', () => { page.BroadcastChannel = function fail() { throw new Error('막힘'); }; }],
  ['보내다 깨지는 통로', () => { page.BroadcastChannel = function make() { return { postMessage: () => { throw new Error('닫힘'); } }; }; }],
])('통로가 이상해도 놓친 알림은 받는다: %s', async (_, before) => {
  const now = await same(syncPair, () => { document.dispatchEvent(new CustomEvent('foms:alert-ack', { detail: { id: 1 } })); }, (player) => { before(); waiting({ id: 3 })(player); });
  expect(noted(now, '확인창')).toHaveLength(1);
});

test('읽는 중인 문서는 다 읽은 뒤에 한 번 묻는다', async () => {
  const now = await same(syncPair, async (player) => {
    expect(sent(player)).toBe(0);
    document.dispatchEvent(new Event('DOMContentLoaded'));
    await player.settle('시작 뒤');
  }, (player) => { waiting()(player); player.readyState = 'loading'; });
  expect(sent(now)).toBe(1);
});

test('이미 도는 것이 있으면 아무것도 하지 않는다', async () => {
  const running = { resync: nothing };
  const now = await same(syncPair, () => { expect(page.FOMSAlertSync).toBe(running); }, () => { page.FOMSAlertSync = running; });
  expect([sent(now), noted(now, '통로 엶').length]).toEqual([0, 0]);
});
