/** 주문을 고친 뒤 목록으로 돌아왔을 때 옛것과 똑같이 새로 읽고 보던 자리로 가는지 본다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { type Player, type Script, clear, last, put, same, tailPair, useFakeClock } from './tail_player';

const RELOAD = 'foms:reload-order-list-after-erp-save';
const SCROLL = 'foms:restore-order-list-scroll';
const here = (): string => window.location.pathname + window.location.search;

beforeEach(useFakeClock);
afterEach(() => { clear(); vi.useRealTimers(); });

/** 뒤로 가기로 왔는지, 저장소에 무엇이 적혀 있는지. */
const arrive = (type: string, saved: Record<string, string>): Script => (player: Player) => {
  player.user.signedIn = false;
  vi.spyOn(performance, 'getEntriesByType').mockReturnValue((type ? [{ type }] : []) as unknown as PerformanceEntryList);
  put(window, 'scrollY', 340);
  Object.entries(saved).forEach(([key, value]) => { sessionStorage.setItem(key, value); });
};

const show = (persisted: boolean): Script => async (player) => {
  player.ready();
  player.note('다 읽음', { ...sessionStorage });
  player.fire(window, 'pageshow', { persisted });
  await player.pass(50);
};

const reloads = (log: unknown[][]): unknown[][] => log.filter(([word]) => word === '새로 읽음');

describe('고친 뒤 목록으로 돌아오기', () => {
  it('뒤로 가기로 돌아오면 새로 읽고 보던 자리를 적는다', async () => {
    const log = await same(tailPair, arrive('back_forward', { [RELOAD]: here() }), show(false));
    expect(reloads(log)).toEqual([['새로 읽음', { [SCROLL]: '340' }]]);
  });

  it('브라우저가 남겨 둔 화면을 되살려도 새로 읽는다', async () => {
    const log = await same(tailPair, arrive('navigate', {}), async (player) => {
      player.ready();
      sessionStorage.setItem(RELOAD, here());
      put(window, 'scrollY', 0);
      player.fire(window, 'pageshow', { persisted: true });
      await player.pass(50);
    });
    expect(reloads(log)).toEqual([['새로 읽음', { [SCROLL]: '0' }]]);
  });

  it.each(['navigate', 'reload', ''])('뒤로 가기가 아니면 표시만 지운다 — "%s"', async (type) => {
    const log = await same(tailPair, arrive(type, { [RELOAD]: here() }), show(false));
    expect(reloads(log)).toEqual([]);
    expect(last(log)).toEqual(['남은 저장', {}]);
  });

  it.each(['/other', '?page=2', 'https://other.test/', 'http://[', ''])('다른 화면의 표시는 그대로 둔다 — "%s"', async (url) => {
    const log = await same(tailPair, arrive('back_forward', { [RELOAD]: url }), show(true));
    expect(reloads(log)).toEqual([]);
    expect(last(log)).toEqual(['남은 저장', { [RELOAD]: url }]);
  });

  it.each([['340', [['내려감', 0, 340]]], ['12.9', [['내려감', 0, 12]]], ['0', []], ['-5', []], ['글', []]])('보던 자리로 간다 — %s', async (saved, moved) => {
    const log = await same(tailPair, arrive('reload', { [SCROLL]: saved }), show(false));
    expect(log.filter(([word]) => word === '내려감')).toEqual(moved);
    expect(last(log)).toEqual(['남은 저장', {}]);
  });

  it('저장소를 막아 둔 브라우저에서도 멈추지 않는다', async () => {
    const block: Script = (player) => {
      arrive('back_forward', {})(player);
      const refuse = (): never => { throw new Error('막힘'); };
      put(window, 'sessionStorage', { getItem: refuse, setItem: refuse, removeItem: refuse, clear: () => undefined });
    };
    const log = await same(tailPair, block, async (player) => {
      player.ready();
      player.fire(window, 'pageshow', { persisted: true });
      await player.pass(50);
      player.note('끝까지 돎');
    });
    expect(reloads(log)).toEqual([]);
  });
});
