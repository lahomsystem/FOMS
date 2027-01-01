import { describe, expect, it } from 'vitest';
import { cardOf, keyOf, MATE, ME, press, run, saved, statusText } from './board-parts-scene';
import { whileLoading } from './flow-during';
import { flow, goAway, heard, hung, pageAnswer, reload, sync, textOf, urls } from './flow-scene';
import { type Answer, ok, refuse, type Step } from './home-screen';

const HOME = 'https://foms.test/erp/production/home';
const COUNTS = `${HOME}?view=counts`;
const DAY = `${HOME}?day=2026-12-17&view=day`;
const counter = (key: string): HTMLElement | null => document.querySelector(`[data-flow-count="${key}"]`);
const mineCount = ok({ counts: { mine: 5, crew: 8 } });
const onBoard = (spot: string): boolean => cardOf(spot).closest('[data-pp-pane]') !== null;
/** 크게 보기에만 있는 카드를 이 상태로 바꾸고 저장이 끝났다고 알린다. */
const wroteAway = (state: string): Step => () => {
  const card = document.querySelector(`[data-pp-away][data-key="${keyOf('1/1')}"]`) as Element;
  card.setAttribute('data-state', state);
  hung().flowWrote('done', [card], {});
};
const addElsewhere: Step = () => {
  const card = document.createElement('div');
  card.innerHTML = `<p data-pp-elsewhere data-order-id="77" data-key="${keyOf('77/1')}"></p>`;
  document.querySelector('[data-pp-pane]')?.append(card);
};

describe('판이 없는 탭', () => {
  it.each(['steps-lead', 'defects-lead'])('비워 둔 숫자를 받아 채운다: %s', async (page) => {
    const seen = await flow(page, [mineCount], []);
    expect(urls(seen)).toEqual([COUNTS]);
    expect([counter('crew')?.textContent, counter('crew')?.hidden]).toEqual(['8', false]);
  });

  it.each<[string, Answer]>([
    ['거절', refuse()], ['끊김', 'cut'], ['JSON 이 아닌 답', [200, '<html>']], ['빈 답', [200, null]], ['숫자가 없는 답', ok({})], ['없는 칸', ok({ counts: { mine: 1 } })], ['음수', ok({ counts: { crew: -1 } })],
  ])('못 받으면 숨긴 채로 둔다: %s', async (_name, answer) => {
    await flow('steps-lead', [answer], []);
    expect(counter('crew')?.hidden).toBe(true);
  });

  it.each(['date-as', 'date-english'])('숫자가 이미 있으면 받지 않고, 저장이 끝나도 화면을 그대로 둔다: %s', async (page) => {
    const seen = await flow(page, [], [() => { hung().flowWrote('done', [], {}); }]);
    expect(urls(seen)).toEqual([]);
  });

  it('도면이 바뀌면 고른 날을 다시 받고, 날을 고르지 않는 탭은 그대로 둔다', async () => {
    expect(urls(await flow('date-lead', [refuse()], [reload]))).toEqual([DAY]);
    expect(urls(await flow('defects-lead', [mineCount], [reload]))).toEqual([COUNTS]);
  });

  it('받는 사이 화면을 떠나면 적지 않는다', async () => {
    const seen = await flow('date-lead', [pageAnswer('date-lead')], [reload], { before: whileLoading(goAway) });
    expect(urls(seen)).toContain(DAY);
  });
});

describe('날짜 판에서 도면을 담는다', () => {
  it('판에서 빼고 숫자를 고치고 어디로 갔는지 알린다', async () => {
    let left = '';
    await flow('board-cutter', [saved('2/2', 'need', [ME])], [() => { left = textOf('[data-pp-count="left"]') ?? ''; }, press('2/2', 'take'), run]);
    expect([left, textOf('[data-pp-count="left"]'), counter('mine')?.textContent]).toEqual(['5', '4', '3']);
    expect(statusText()).toContain(' · 내 공정에 담았어요');
    expect(cardOf('2/2').hasAttribute('data-pp-away')).toBe(true);
  });

  it('넘겨 보는 부품이 없으면 카드를 지우고, 숨긴 숫자는 건드리지 않는다', async () => {
    const hide: Step = () => {
      Reflect.deleteProperty(window, 'FomsPartsSwipe');
      (counter('mine') as HTMLElement).hidden = true;
    };
    await flow('board-cutter', [saved('2/2', 'need', [ME])], [hide, press('2/2', 'take'), run]);
    expect(document.querySelector(`[data-key="${keyOf('2/2')}"]`)).toBeNull();
    expect(counter('mine')?.textContent).toBe('2');
  });

  it('[기본]으로 끝낸 카드는 판에 남긴다', async () => {
    await flow('board-cutter', [saved('2/2', 'basic')], [press('2/2', 'basic'), run]);
    expect(onBoard('2/2')).toBe(true);
    expect(statusText()).not.toContain('담았어요');
  });

  it('반장의 판은 카드를 그대로 두고 [작업 중] 숫자만 다시 받는다', async () => {
    const seen = await flow('board-lead', [saved('2/2', 'basic'), mineCount], [press('2/2', 'basic'), run]);
    expect(urls(seen).slice(1)).toEqual([COUNTS]);
    expect([onBoard('2/2'), counter('crew')?.textContent]).toEqual([true, '8']);
  });

  it('크게 보기에서 끝낸 내 카드는 고른 날을 다시 받아 판에 돌려놓는다', async () => {
    const day = pageAnswer('board-assembler', (home) => { home.querySelector('[data-foms-home-daypane]')?.setAttribute('data-again', '1'); });
    const seen = await flow('board-assembler', [day, mineCount], [wroteAway('need'), wroteAway('done')]);
    expect(urls(seen)).toEqual([DAY, COUNTS]);
    expect(document.querySelector('[data-again]')).not.toBeNull();
  });
});

describe('30초마다 받아 온 표시', () => {
  it('반장이 나에게 준 도면이면 고른 날을 다시 받고, 다른 사람의 표시면 받지 않는다', async () => {
    const seen = await flow('board-cutter', [heard('2/2', 'need', [MATE]), heard('1/3', 'need', [ME]), refuse()], [sync, sync]);
    expect(urls(seen).slice(2)).toEqual([DAY]);
  });

  it('판에 없는 도면이 내 것이 아니게 되면 고른 날을 다시 받는다', async () => {
    const seen = await flow('board-cutter', [heard('77/1', 'done'), refuse()], [sync]);
    expect(urls(seen).slice(1)).toEqual([DAY]);
  });

  it.each<[string, Answer, Step[]]>([
    ['내가 하는 도면', heard('77/1', 'need', [ME]), []],
    ['다른 파트의 표시', heard('77/1', 'done', [], { part: 'assemble' }), []],
    ['도면이 온 뒤 남은 주문 카드', heard('77/1', 'none', [], { drawing_key: '@order' }), []],
    ['다른 공장 카드로 보이는 도면', heard('77/1', 'done'), [addElsewhere]],
  ])('판에 없어도 다시 받지 않는다: %s', async (_name, answer, first) => {
    const seen = await flow('board-cutter', [answer], [...first, sync]);
    expect(urls(seen)).toHaveLength(1);
  });

  it('반장의 판은 카드만 고친다', async () => {
    const seen = await flow('board-lead', [heard('2/2', 'need', [MATE]), heard('77/1', 'done')], [sync, sync]);
    expect(urls(seen)).toHaveLength(2);
  });
});
