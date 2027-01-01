/** 화면을 받는 사이에 저장하거나 날을 바꾸거나 받지 못했을 때, 옛 화면이 남지 않는지 본다. */
import { describe, expect, it, vi } from 'vitest';
import { close, keyOf, MATE, mark, ME, press, run, saved } from './board-parts-scene';
import { whileLoading, wrote } from './flow-during';
import { flow, heard, pageAnswer, reload, sync, urls } from './flow-scene';
import { type Answer, ok, refuse, type Scene, type Step, wait } from './home-screen';
import { floor, signal, synced } from './sync-scene';

const HOME = 'https://foms.test/erp/production/home';
const dayUrl = (key: string): string => `${HOME}?day=${key}&view=day`;
const seenCards = (): string[] => [...document.querySelectorAll('[data-pp-card]')].map((card) => card.getAttribute('data-order-id') ?? '');
const show = (open: boolean): Step => () => { (document.querySelector('[data-pp-viewer]') as HTMLElement).hidden = !open; };
const before = pageAnswer('mine-cutter');
/** 14번을 끝낸 뒤의 '내 공정'. */
const after = pageAnswer('mine-cutter', (home) => { home.querySelector('[data-order-id="14"]')?.remove(); });

describe('받는 사이에 저장했을 때', () => {
  it('저장하기 전 화면은 버리고 새로 받는다', async () => {
    const seen = await flow('mine-cutter', [before, after], [reload], { before: whileLoading(wrote) });
    expect([urls(seen), seenCards()]).toEqual([[HOME, HOME], ['6']]);
  });

  it('창이 열린 동안에는 받지 않고, 닫힌 뒤 한 번만 받는다', async () => {
    let waiting: unknown[] = [];
    const seen = await flow('mine-cutter', [after], [show(true), reload, wrote, reload, reload, wait(1000), () => { waiting = seenCards(); }, show(false), wait(400)]);
    expect([waiting, urls(seen), seenCards()]).toEqual([['14', '6'], [HOME], ['6']]);
  });

  it('받는 사이 창이 열렸으면 버리고, 닫힌 뒤 새로 받는다', async () => {
    const seen = await flow('mine-cutter', [before, after], [reload, wait(1000), show(false), wait(400)], { before: whileLoading(show(true)) });
    expect([urls(seen), seenCards()]).toEqual([[HOME, HOME], ['6']]);
  });

  it('확인 창에서 끝내면 창이 닫힌 뒤 한 번만 받는다', async () => {
    const seen = await flow('mine-cutter', [saved('14/1', 'done', [{ ...ME, done: true }]), after], [press('14/1', 'done'), run, close, wait(1000)]);
    expect([urls(seen).slice(1), seenCards()]).toEqual([[HOME], ['6']]);
  });
});

describe('받는 사이에 다른 날을 골랐을 때', () => {
  it('앞서 고른 날의 판은 끼우지 않고, 새로 고른 날을 받는다', async () => {
    const pane = pageAnswer('board-cutter', (home) => { home.querySelector('[data-foms-home-daypane]')?.setAttribute('data-again', '1'); });
    const pick = (): void => {
      document.querySelector('[data-foms-home-daybtn].is-on')?.classList.remove('is-on');
      document.querySelector('[data-foms-home-daybtn="2026-12-18"]')?.classList.add('is-on');
    };
    const seen = await flow('board-cutter', [pane, pane], [reload], { before: whileLoading(pick) });
    expect(urls(seen)).toEqual([dayUrl('2026-12-17'), dayUrl('2026-12-18')]);
    expect(document.querySelector('[data-again]')).toBeNull();
  });
});

describe('화면을 받지 못했을 때', () => {
  const swap: Scene['swap'] = {
    parts: async () => { (await import('../../../frontend/production_floor/board/parts')).startParts(); },
    'parts-sync': async () => { (await import('../../../frontend/production_floor/board/sync')).startSync(); },
    'parts-live': async () => { (await import('../../../frontend/production_floor/board/live')).startLive(); },
    flow: async () => { (await import('../../../frontend/production_floor/flow/flow')).startFlow(); },
  };
  const later = wait(1000);
  const again = [signal(14), later, signal(14), later, signal(14), later];
  const drawings = synced([], { blocks: { 14: { dkeys: [keyOf('14/2')] } } });
  const held = synced([], { blocks: { 14: { hold: '보류' } } });
  const pages = (seen: { log: unknown[][] }): number => seen.log.filter(([kind, url]) => kind === 'fetch' && !String(url).startsWith('/api/')).length;

  it.each<[string, Answer, Answer]>([
    ['도면이 바뀜 · 끊김', drawings, 'cut'], ['도면이 바뀜 · 거절', drawings, refuse()], ['도면이 바뀜 · 빈 답', drawings, [200, '']], ['보류를 검', held, 'cut'],
  ])('다음에 표시를 받을 때 다시 받고, 받은 뒤에는 그만 받는다: %s', async (_name, blocks, lost) => {
    const seen = await floor('mine-cutter', [blocks, lost, blocks, [200, '<p>다른 화면</p>'], blocks], again, { swap });
    expect(pages(seen)).toBe(2);
  });

  it('날짜 판도 다시 받는다', async () => {
    const blocks = synced([], { blocks: { 2: { dkeys: ['orders/2/drawing/new.png'] } } });
    const seen = await floor('board-cutter', [blocks, 'cut', blocks, 'cut', blocks, 'cut'], [signal(2), later, signal(2), later, signal(2), later], { swap });
    expect(pages(seen)).toBe(3);
  });
});

describe("'작업 중'에 없던 도면", () => {
  const at = (query: string) => (): void => { window.history.replaceState(null, '', `/erp/production/home${query}`); };
  const pages = (seen: Parameters<typeof urls>[0]): string[] => urls(seen).filter((url) => !url.startsWith('/api/'));
  const started = (...spots: string[]): Answer => ok({
    marks: spots.map((spot) => mark(spot, 'need', [MATE], { part: 'cut' })), blocks: {}, server_time: '2026-12-16T05:00:30.000000',
  });
  const crew = pageAnswer('crew-lead');

  it('새로 시작했으면 다시 받고, 여러 장이어도 한 번만 받는다', async () => {
    expect(pages(await flow('crew-lead', [started('77/1', '78/1', '79/1'), crew], [sync]))).toHaveLength(1);
  });

  it('끝났거나 미정이면 그대로 둔다', async () => {
    expect(pages(await flow('crew-lead', [heard('77/1', 'done'), heard('78/1', 'none')], [sync, sync]))).toEqual([]);
  });

  it.each([['?tab=crew&part=cut', 1], ['?tab=crew&part=all', 1], ['?tab=crew&part=assemble', 0]])('고른 파트의 도면일 때만 받는다: %s', async (query, times) => {
    const seen = await flow('crew-lead', times ? [started('77/1'), crew] : [started('77/1')], [sync], { before: at(query) });
    vi.restoreAllMocks();
    at('')();
    expect(pages(seen)).toHaveLength(times);
  });
});
