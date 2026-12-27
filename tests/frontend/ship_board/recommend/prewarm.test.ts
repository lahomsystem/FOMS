/** 추천을 미리 계산해 달라고 부탁하는 일이 옛 화면과 같은지 본다. */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { cut, delayed, json } from '../../support/server';
import type { Watch } from '../watched';
import { useHandClock } from '../watched';
import { PREWARM, play, screen, swap, table } from './scenes';

useHandClock();

let coarse = false;
let wide = true;

beforeEach(() => {
  coarse = false;
  wide = true;
  vi.spyOn(window, 'matchMedia').mockImplementation((query) => ({ matches: query.includes('coarse') ? coarse : wide }) as MediaQueryList);
  Reflect.deleteProperty(window, 'requestIdleCallback');
});

const SEVEN = screen(table([1, 2, 3, 4, 5, 6, 7]));
const wait = (watch: Watch): Promise<void> => watch.wait(1700);

describe('미리 부탁하기', () => {
  it('넓은 PC 에서는 잠시 뒤 다섯 개씩 부탁하고 끝났다고 적는다', async () => {
    let kept: string[] = [];
    const seen = await play({
      markup: SEVEN,
      answers: (server) => server.on(PREWARM, () => json({ success: true })),
      act: async (watch) => { await wait(watch); kept = Object.keys(sessionStorage); watch.note(...kept); },
    });
    expect(seen.requests.map(({ body }) => (body as { order_ids: number[] }).order_ids)).toEqual([[1, 2, 3, 4, 5], [6, 7]]);
    expect(kept.some((key) => key.startsWith('shipment-asrec-prewarm:') && key.endsWith(':1,2,3,4,5,6,7'))).toBe(true);
  });

  it.each([['손으로 누르는 기기', true, true], ['좁은 화면', false, false]])('%s 에서는 부탁하지 않는다', async (_name, isCoarse, isWide) => {
    coarse = isCoarse;
    wide = isWide;
    expect((await play({ markup: SEVEN, act: wait })).requests).toEqual([]);
  });

  it('주문이 없으면 부탁하지 않는다', async () => {
    expect((await play({ markup: screen(table([], [9])), act: wait })).requests).toEqual([]);
  });

  it('끊겨도 다음 묶음을 부탁한다', async () => {
    const seen = await play({ markup: SEVEN, answers: (server) => server.on(PREWARM, () => cut), act: wait });
    expect(seen.requests).toHaveLength(2);
  });

  it('부탁하는 중이거나 끝난 것은 화면이 바뀌어도 다시 부탁하지 않는다', async () => {
    const seen = await play({
      markup: SEVEN,
      answers: (server) => server.on(PREWARM, () => json({ success: true })),
      act: async (watch) => {
        await watch.step(() => swap(SEVEN));
        await wait(watch);
        await watch.step(() => swap(SEVEN));
        await wait(watch);
      },
    });
    expect(seen.requests).toHaveLength(2);
  });

  it('답이 안 온 동안에도 다시 부탁하지 않는다', async () => {
    const seen = await play({
      markup: SEVEN,
      answers: (server) => server.on(PREWARM, () => delayed().reply),
      act: async (watch) => { await wait(watch); await watch.step(() => swap(SEVEN)); await wait(watch); },
    });
    expect(seen.requests).toHaveLength(1);
  });

  it('주문이 달라지면 새로 부탁한다', async () => {
    const seen = await play({
      markup: SEVEN,
      answers: (server) => server.on(PREWARM, () => json({ success: true })),
      act: async (watch) => { await wait(watch); await watch.step(() => swap(screen(table([1, 2])))); await wait(watch); },
    });
    expect(seen.requests).toHaveLength(3);
  });

  it('브라우저가 한가할 때를 알려 주면 그때 부탁한다', async () => {
    const idle = vi.fn((run: () => void) => { run(); return 1; });
    vi.stubGlobal('requestIdleCallback', idle);
    const seen = await play({ markup: SEVEN, answers: (server) => server.on(PREWARM, () => json({ success: true })), act: (watch) => watch.step() });
    expect(seen.requests).toHaveLength(2);
    expect(idle.mock.calls.map((call) => (call as unknown[])[1])).toEqual([{ timeout: 8000 }, { timeout: 8000 }]);
  });

  it('저장소가 막혀 있어도 부탁한다', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('막힘'); });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('막힘'); });
    const seen = await play({ markup: SEVEN, answers: (server) => server.on(PREWARM, () => json({ success: true })), act: wait });
    expect(seen.requests).toHaveLength(2);
  });
});
