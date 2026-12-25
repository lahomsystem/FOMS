import { describe, expect, it, vi } from 'vitest';
import { cardOf, MATE, ME, press, run, saved } from './board-parts-scene';
import { flow, goAway, heard, sync, textOf, urls } from './flow-scene';
import { type Answer, ok, refuse, type Seen, type Step } from './home-screen';

const COUNTS = '/erp/production/home?view=counts';
const colorOf = (spot: string): string => cardOf(spot).querySelector('[data-pp-colorn]')?.textContent ?? '';
const forgot = (seen: Seen): string[] => seen.log.filter(([kind]) => kind === 'forget').map(([, url]) => String(url));
const written = (detail?: unknown): Step => () => { document.dispatchEvent(new CustomEvent('foms:prod-parts-written', { detail })); };
const updated: Step = () => { document.dispatchEvent(new CustomEvent('foms:part-card-updated')); };
const steps = (): string | undefined => textOf('.foms-prod-home__navtab[href$="tab=steps"] small');
const changes = (): Element | null => document.querySelector('.foms-prod-home__navtab[href$="tab=changes"] small');
const counts = (making: unknown, changed: unknown): Answer => ok({ counts: { making, changed, crew: 6 } });

describe('카드가 바뀌면 다른 탭의 옛 화면을 버린다', () => {
  it('지금 주소와 위 탭의 주소를 모두 버린다', async () => {
    const seen = await flow('board-cutter', [], [updated]);
    expect(forgot(seen)).toHaveLength(6);
    expect(forgot(seen)[0]).toBe('https://foms.test/erp/production/home');
  });

  it('셸이 없으면 버릴 것도 없다', async () => {
    const seen = await flow('board-cutter', [], [updated, written({ action: 'complete' })], { before: () => { vi.stubGlobal('FOMS_ERP_SHELL', undefined); } });
    expect([forgot(seen), urls(seen)]).toEqual([[], []]);
  });

  it('화면을 떠나면 아무것도 하지 않는다', async () => {
    const seen = await flow('board-lead', [], [goAway, updated, written({ action: 'complete' })]);
    expect([forgot(seen), urls(seen)]).toEqual([[], []]);
    const early = await flow('board-lead', [], [() => { document.querySelector('[data-foms-prod-home]')?.remove(); }, updated, written({ action: 'complete' })]);
    expect([forgot(early), urls(early)]).toEqual([[], []]);
  });
});

describe('주문이 바뀐 저장이면 위 탭 숫자를 다시 받는다', () => {
  it.each([
    [{ action: 'complete' }], [{ action: 'factory', data: null }], [{ action: 'take', data: { run_started: [2] } }],
    [{ action: 'cancel', data: { run_cancelled: true } }], [{ action: 'done', data: { order_step: 'cut' } }], [{ action: 'bulk', data: { order_steps: ['cut'] } }],
  ])('%j', async (detail) => {
    const seen = await flow('board-lead', [counts(9, 0)], [written(detail)]);
    expect(urls(seen)).toEqual([COUNTS]);
    expect([steps(), changes()?.textContent, changes()?.classList.contains('is-hot')]).toEqual(['9', '0', false]);
  });

  it('주문이 그대로거나 [남은 공정] 탭이 없으면 받지 않는다', async () => {
    const quiet = [written({ action: 'done', data: { run_started: [], order_steps: [] } }), written()];
    expect(urls(await flow('board-lead', [], quiet))).toEqual([]);
    expect(urls(await flow('board-cutter', [], [written({ action: 'complete' })]))).toEqual([]);
  });

  it('바뀐 것이 있으면 빨간 점을 단다', async () => {
    await flow('board-lead', [counts(1, 0), counts('많음', 4)], [written({ action: 'complete' }), written({ action: 'complete' })]);
    expect([steps(), changes()?.textContent, changes()?.classList.contains('is-hot')]).toEqual(['1', '4', true]);
  });

  it.each<[string, Answer]>([
    ['거절', refuse()], ['끊김', 'cut'], ['JSON 이 아닌 답', [200, '<html>']], ['빈 답', [200, null]], ['숫자가 없는 답', ok(null)], ['실패로 온 답', [200, { success: false, data: { counts: { making: 1 } } }]],
  ])('숫자를 못 받으면 그대로 둔다: %s', async (_name, answer) => {
    await flow('board-lead', [answer], [written({ action: 'complete' })]);
    expect(steps()).toBe('15');
  });

  it('받는 사이 화면을 떠나면 적지 않는다', async () => {
    const seen = await flow('board-lead', [counts(9, 0)], [() => { written({ action: 'complete' })(); goAway(); }]);
    expect(urls(seen)).toEqual([COUNTS]);
  });
});

// 옛것과 새것을 한 번씩 돌리므로 적은 것이 두 벌이다. 뒤쪽 새것만 본다.
describe('같은 색 장 수를 다시 센다', () => {
  it('첫 카드를 끝내면 다음 카드로 옮기고, 한 장만 남으면 지운다', async () => {
    const seen: string[] = [];
    const look: Step = () => { seen.push(['2/2', '1/3', '29/2'].map(colorOf).join('|')); };
    const basic = (spot: string): Answer => saved(spot, 'basic');
    const recount = counts(15, 3);
    await flow('board-lead', [basic('2/2'), recount, basic('1/3'), recount], [press('2/2', 'basic'), run, look, press('1/3', 'basic'), run, look]);
    expect(seen.slice(-2)).toEqual(['|같은 색 2장|', '||']);
  });

  it('작업 중이 되거나 막혀 처음 자리를 떠난 카드는 빼고, 돌아오면 다시 센다', async () => {
    const seen: string[] = [];
    const look: Step = () => { seen.push(['2/2', '1/3', '29/2'].map(colorOf).join('|')); };
    await flow('board-lead', [heard('2/2', 'need', [MATE]), heard('2/2', 'none')], [
      sync, look, sync, look,
      () => { cardOf('1/3').setAttribute('data-pp-block', 'hold'); updated(); }, look,
    ]);
    expect(seen.slice(-3)).toEqual(['|같은 색 2장|', '같은 색 3장||', '같은 색 2장||']);
  });

  it('담아서 판에서 빠진 카드는 세지 않는다', async () => {
    await flow('board-cutter', [saved('2/2', 'need', [ME])], [press('2/2', 'take'), run]);
    expect([colorOf('1/3'), colorOf('29/2')]).toEqual(['같은 색 2장', '']);
  });

  it('색 묶음이 없는 파트는 그대로 둔다', async () => {
    await flow('board-assembler', [], [updated]);
    expect(document.querySelector('[data-pp-colorn]')).toBeNull();
  });
});
