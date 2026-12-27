/** 작업 시트의 큰 도면을 손가락으로 넘기는 일을 옛 `sheet-swipe` 와 견준다. */
import { describe, expect, it, vi } from 'vitest';
import type { Log } from './browser';
import { find } from './home-scene';
import { changed, click, type Seen, type Step, together, wait } from './home-screen';
import { sheet, swapped, useViewer } from './sheet-page-scene';
import { send } from './touch-scene';

const STAGE = '[data-foms-sheet-dwg-open]';
const start = async (): Promise<void> => { (await import('../../../frontend/production_floor/sheet-more/swipe')).startSheetSwipe(); };

let log: Log = [];
type Point = [x: number, y?: number];
const points = (list: Point[]): object[] => list.map(([clientX, clientY = 100]) => ({ clientX, clientY }));

const touch = (type: string, now: Point[], gone: Point[] = [], more: object = {}): Step => () => {
  send(find(STAGE), type, { touches: points(now), changedTouches: points(gone), ...more }, log);
};
const down = touch('touchstart', [[400]]);
const up = (x: number, y?: number, more?: object): Step => touch('touchend', [], [[x, y]], more);
/** 천천히 민다. */
const drag = (x: number, y?: number): Step[] => [down, wait(300), touch('touchmove', [[x, y]]), up(x, y)];

const swipe = (steps: Step[], before?: () => void, page = 'sheet-lead-24'): Promise<Seen> => sheet(page, [], steps, {
  swap: { 'sheet-swipe': start }, before: (now) => { log = now; useViewer(now); before?.(); },
});
const zoomed = (scale: number) => (): void => { vi.stubGlobal('visualViewport', Object.assign(new EventTarget(), { scale })); };

const shown = (): number => Array.from(document.querySelectorAll('[data-foms-sheet-dwg-th]')).findIndex((node) => node.classList.contains('is-on'));
const viewed = (seen: Seen): number => seen.log.filter(([kind]) => kind === 'viewer').length;
const stopped = (seen: Seen): unknown[] => seen.log.filter(([kind]) => kind === 'touchend').map(([, prevented]) => prevented);

describe('도면을 손가락으로 밀 때', () => {
  it('왼쪽으로 밀면 다음, 오른쪽으로 밀면 앞 도면이다', async () => {
    const seen = await swipe([...drag(343), ...drag(457)]);
    expect(changed(seen)).toEqual([false, false, false, true, false, false, false, true]);
    expect(stopped(seen)).toEqual([true, true]);
    expect(shown()).toBe(0);
    await swipe(drag(300));
    expect(shown()).toBe(1);
  });

  it('빠르게 튕기면 조금만 밀어도 넘긴다', async () => {
    await swipe([down, wait(249), up(369)]);
    expect(shown()).toBe(1);
    for (const steps of [[down, wait(250), up(369)], [down, wait(249), up(370)]]) {
      expect(stopped(await swipe(steps))).toEqual([false]);
      expect(shown()).toBe(0);
    }
  });

  it.each<[string, Step[]]>([
    ['56px 까지만 밀면', drag(344)],
    ['위아래로 더 밀면', drag(300, 184)],
    ['두 손가락이 닿으면', [down, touch('touchstart', [[400], [500]]), touch('touchend', [[300]], [[500]]), up(300)]],
    ['다른 칸에 둘째 손가락이 닿으면', [down, touch('touchmove', [[300], [500]]), up(300)]],
    ['끊기면', [down, touch('touchcancel', [], [[300]]), up(300)]],
    ['손가락이 하나 남으면', [down, touch('touchend', [[400]], [[300]])]],
    ['댄 적이 없으면', [up(300)]],
  ])('%s 넘기지 않는다', async (_name, steps) => {
    const seen = await swipe(steps);
    expect(shown()).toBe(0);
    expect(stopped(seen)).not.toContain(true);
  });

  it('화면을 키워 둔 동안에는 넘기지 않는다', async () => {
    await swipe(drag(300), zoomed(1.5));
    expect(shown()).toBe(0);
    await swipe(drag(300), zoomed(1));
    expect(shown()).toBe(1);
  });

  it('브라우저가 막지 못하게 한 손짓이어도 넘긴다', async () => {
    const seen = await swipe([down, wait(300), up(300, 100, { cancelable: false })]);
    expect(stopped(seen)).toEqual([false]);
    expect(shown()).toBe(1);
  });
});

describe('민 뒤에 따라오는 누르기', () => {
  it('한 번만 막고, 그다음 누르기는 크게 보기를 연다', async () => {
    const seen = await swipe([...drag(300), wait(600), click(STAGE), click(STAGE)]);
    expect(viewed(seen)).toBe(1);
  });

  it('조금 지나서 누르거나 그냥 두드리면 막지 않는다', async () => {
    expect(viewed(await swipe([...drag(300), wait(601), click(STAGE)]))).toBe(1);
    expect(viewed(await swipe([down, up(402), click(STAGE)]))).toBe(1);
  });
});

describe('도면 칸이 바뀔 때', () => {
  const redraw: Step = () => { find(STAGE).replaceWith(find(STAGE).cloneNode(true)); };

  it('새로 그린 칸도 맡고, 같은 칸은 두 번 맡지 않는다', async () => {
    for (const name of ['foms:erp-shell-fragment-swapped', 'foms:main-content-swapped']) {
      const seen = await swipe([redraw, swapped(name), swapped(name), together(down, up(300))]);
      expect(changed(seen)).toEqual([false, false, false, true]);
      expect(shown()).toBe(1);
    }
  });

  it('도면이 없거나 작업 시트가 아니면 아무 일도 하지 않는다', async () => {
    const without = await swipe([swapped('foms:main-content-swapped')], undefined, 'sheet-lead-16');
    expect(changed(without)).toEqual([false]);
    const alone = await swipe(drag(300), () => document.querySelectorAll('[data-foms-sheet-dwg-prev], [data-foms-sheet-dwg-next]').forEach((node) => node.remove()));
    expect([changed(alone).includes(true), stopped(alone)]).toEqual([false, [true]]);
    await swipe([swapped('foms:main-content-swapped')], () => find('[data-foms-prod-sheet-page]').removeAttribute('data-foms-prod-sheet-page'));
  });
});
