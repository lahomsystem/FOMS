import { describe, expect, it, vi } from 'vitest';
import { cardOf, keyOf } from './board-parts-scene';
import { type Answer, click, type Step, wait } from './home-screen';
import { floor, leave, line, onlyNew, signal, synced } from './sync-scene';

const STORE = 'foms.prod.drawingFresh.v1';
const NOW = Date.parse('2026-12-16T14:00:00+09:00');
const DAY = 24 * 3600 * 1000;
const kept = (): string[] => Object.keys(JSON.parse(localStorage.getItem(STORE) ?? '{}') as object);
const stored = (data: unknown): Record<string, string> => ({ [STORE]: typeof data === 'string' ? data : JSON.stringify(data) });
const fresh = (spot: string, at = NOW - DAY): Record<string, number> => ({ [`${spot.split('/')[0]}|${keyOf(spot)}`]: at });
const badge = (spot: string): string | undefined => cardOf(spot).querySelector('[data-pp-fresh]')?.outerHTML;
const drawings = (order: number, ...spots: string[]) => synced([], { blocks: { [order]: { dkeys: spots.map(keyOf) } } });
/** 화면을 다시 받은 횟수. 시험에서는 답을 주지 않아 화면은 그대로다. */
const reloads = (seen: { log: unknown[][] }): number => seen.log.filter(([kind, url]) => kind === 'fetch' && !String(url).startsWith('/api/')).length;
/** 화면을 받기는 했지만 바꿀 자리가 없는 답. 못 받으면 다음에 또 받으므로 받은 것으로 해 둔다. */
const received: Answer = [200, '<p>다른 화면</p>'];
const later = wait(1000);

describe('받은 도면 목록이 화면과 다를 때', () => {
  it('화면의 도면이 목록에서 빠졌으면 화면을 다시 받고 새 도면을 기억한다', async () => {
    const seen = await floor('mine-cutter', [drawings(14, '14/2'), 'cut'], [signal(14), later]);
    expect(reloads(seen)).toBe(1);
    expect(kept()).toEqual([`14|${keyOf('14/2')}`]);
  });

  it('같은 목록으로는 다시 받지 않고, 목록이 또 바뀌면 다시 받는다', async () => {
    const answers = [drawings(14, '14/2', '14/3'), received, drawings(14, '14/3', '14/2'), drawings(14, '14/2', '14/4'), received];
    const seen = await floor('mine-cutter', answers, [signal(14), later, signal(14), later, signal(14), later]);
    expect(reloads(seen)).toBe(2);
    expect(kept()).toEqual([`14|${keyOf('14/2')}`, `14|${keyOf('14/3')}`, `14|${keyOf('14/4')}`]);
  });

  it('카드가 목록보다 적기만 하면 그대로 두고, 그 뒤에 목록이 바뀌면 다시 받는다', async () => {
    const seen = await floor('mine-cutter', [drawings(14, '14/1', '14/2'), drawings(14, '14/1', '14/2', '14/3'), 'cut'], [signal(14), later, signal(14), later]);
    expect(reloads(seen)).toBe(1);
    expect(kept()).toEqual([`14|${keyOf('14/3')}`]);
  });

  it('도면이 없던 주문에 도면이 생기면 다시 받는다', async () => {
    const empty: Step = () => { cardOf('14/1').setAttribute('data-key', '@order'); };
    const seen = await floor('mine-cutter', [drawings(14), drawings(14, '14/1'), 'cut'], [empty, signal(14), later, signal(14), later]);
    expect(reloads(seen)).toBe(1);
    expect(kept()).toEqual([`14|${keyOf('14/1')}`]);
  });

  it('도면 자리에 적힌 약속 글은 기억하지 않는다', async () => {
    await floor('mine-cutter', [synced([], { blocks: { 14: { dkeys: ['', '@order', keyOf('14/2')] } } }), 'cut'], [signal(14), later]);
    expect(kept()).toEqual([`14|${keyOf('14/2')}`]);
  });

  it('도면 목록이 없거나 이상하면 넘긴다', async () => {
    const seen = await floor('mine-cutter', [synced([], { blocks: { 14: null, 6: { dkeys: '없음' } } })], [signal(14), later]);
    expect(reloads(seen)).toBe(0);
    expect(kept()).toEqual([]);
  });

  it('화면을 다시 받는 부품이 없으면 하던 대로 둔다', async () => {
    const swap = {
      'parts-sync': async () => { (await import('../../../frontend/production_floor/board/sync')).startSync(); },
      'parts-live': async () => { (await import('../../../frontend/production_floor/board/live')).startLive(); },
    };
    const seen = await floor('mine-cutter', [drawings(14, '14/2')], [signal(14), later], { swap, scripts: ['lang', 'home', 'parts-sync', 'parts-live'] });
    expect(reloads(seen)).toBe(0);
    expect(kept()).toEqual([]);
  });

  it('받는 사이에 화면을 떠났으면 다시 받지 않는다', async () => {
    const seen = await onlyNew('mine-cutter', [drawings(14, '14/2')], [() => { signal(14)(); leave(); }, later]);
    expect(reloads(seen)).toBe(0);
    expect(kept()).toEqual([]);
  });
});

describe("'방금 도면 바뀜'", () => {
  it('기억해 둔 도면의 카드에 붙이고, 크게 보면 뗀다', async () => {
    const seen = await floor('board-lead', [], [
      () => badge('2/1'), click(`[data-key="${keyOf('2/2')}"] [data-pp-open]`), click(`[data-key="${keyOf('2/1')}"] .pp-item`),
      click(`[data-key="${keyOf('2/1')}"] [data-pp-open]`), later,
    ], { local: stored({ ...fresh('2/1'), ...fresh('1/1'), ...fresh('99/1') }) });
    expect(seen.shots[3]?.[1].html).toContain('<p class="pp-fresh" data-pp-fresh="1">방금 도면 바뀜</p><div class="pp-duerow">');
    expect(badge('2/1')).toBeUndefined();
    expect(badge('1/1')).toBeDefined();
    expect(kept()).toEqual([...Object.keys(fresh('1/1')), ...Object.keys(fresh('99/1'))]);
  });

  it('사흘이 지났거나 이상한 기억은 지운다', async () => {
    await floor('board-lead', [], [], { local: stored({ ...fresh('2/1', NOW - 3 * DAY), ...fresh('1/1', NOW - 3 * DAY + 1), ...{ '3|x': '어제' } }) });
    expect(badge('2/1')).toBeUndefined();
    expect(badge('1/1')).toBeDefined();
    expect(kept()).toEqual(Object.keys(fresh('1/1')));
  });

  it.each(['{깨짐', '[1]', 'null', '7'])('기억이 %s 이면 없는 것으로 본다', async (text) => {
    const seen = await floor('mine-cutter', [drawings(14, '14/2'), 'cut'], [signal(14), later], { local: stored(text) });
    expect(reloads(seen)).toBe(1);
    expect(kept()).toEqual([`14|${keyOf('14/2')}`]);
  });

  it('기억을 쓸 수 없는 기기에서도 화면은 다시 받는다', async () => {
    const before = (): void => {
      vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('자리가 없습니다'); });
    };
    const seen = await floor('mine-cutter', [drawings(14, '14/2'), 'cut'], [signal(14), later], { before });
    expect(reloads(seen)).toBe(1);
    expect(seen.log.filter(([kind]) => kind === 'error')).toEqual([]);
  });

  it('카드를 다시 그려 사라지면 모아서 다시 붙인다', async () => {
    const wipe: Step = () => { cardOf('2/1').querySelector('[data-pp-fresh]')?.remove(); cardOf('2/1').querySelector('.pp-duerow')?.remove(); };
    const seen = await floor('board-lead', [synced([line('cut', '2/1', 'need', { picked_by_name: '김철수' })])], [wipe, wait(59), wait(1), signal(2), later], { local: stored(fresh('2/1')) });
    expect(seen.shots[2]?.[1].html).not.toContain('data-pp-fresh');
    expect(cardOf('2/1').lastElementChild?.hasAttribute('data-pp-fresh')).toBe(true);
    expect(cardOf('2/1').querySelectorAll('[data-pp-fresh]')).toHaveLength(1);
  });

  it('다른 공장 카드와 크게 볼 수 없는 카드에는 붙이지 않는다', async () => {
    await floor('board-lead', [], [], {
      local: stored({ ...fresh('2/1'), ...fresh('1/1'), ...fresh('3/1') }),
      before: () => { cardOf('2/1').setAttribute('data-pp-elsewhere', ''); cardOf('1/1').querySelector('[data-pp-open]')?.remove(); },
    });
    expect([badge('2/1'), badge('1/1')]).toEqual([undefined, undefined]);
    expect(badge('3/1')).toBeDefined();
  });

  it('영어 화면에는 영어로 붙인다', async () => {
    await floor('board-english', [], [], { local: stored(fresh('2/1')) });
    expect(badge('2/1')).toBeDefined();
    expect(badge('2/1')).not.toMatch(/[가-힣]/);
  });

  it('화면을 떠난 뒤에는 붙이려던 것도 그만둔다', async () => {
    const reads: string[] = [];
    const watch: Step = () => { vi.spyOn(Storage.prototype, 'getItem').mockImplementation((name) => { reads.push(name); return null; }); };
    await onlyNew('board-lead', [], [() => { cardOf('2/1').append('글'); }, leave, watch, click('main'), later], { local: stored(fresh('2/1')) });
    expect(reads).not.toContain(STORE);
  });
});
