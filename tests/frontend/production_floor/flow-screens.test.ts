import { describe, expect, it } from 'vitest';
import { cardOf, close, MATE, ME, modalText, press, run, saved } from './board-parts-scene';
import { whileLoading } from './flow-during';
import { flow, goAway, heard, pageAnswer, reload, sync, textOf, urls } from './flow-scene';
import { type Answer, click, refuse, type Step, wait } from './home-screen';

const HOME = 'https://foms.test/erp/production/home';
const DAY = `${HOME}?day=2026-12-17&view=day`;
const day = (key: string): Step => click(`[data-flow-day="${key}"]`);
const pressed = (): string | null | undefined => document.querySelector('[data-flow-day][aria-pressed="true"]')?.getAttribute('data-flow-day');
const seenCards = (): string[] => [...document.querySelectorAll('[data-pp-card]:not(.fpf-off)')].map((card) => card.getAttribute('data-order-id') ?? '');
const countOf = (key: string): string | undefined => textOf(`[data-flow-count="${key}"]`);
/** 14번을 끝내고 다시 받은 '내 공정'. */
const after = (edit: (home: HTMLElement) => void = () => {}): Answer => pageAnswer('mine-cutter', (home) => {
  home.querySelector('[data-order-id="14"]')?.remove();
  (home.querySelector('[data-flow-count="mine"]') as HTMLElement).textContent = '1';
  edit(home);
});

describe('날짜 띠로 내 공정을 거른다', () => {
  it('고른 날의 카드만 남기고 빈 묶음을 숨긴다', async () => {
    let one: unknown[] = [];
    await flow('mine-cutter', [], [day('recent'), () => { one = [seenCards(), pressed()]; }, day('later')]);
    expect(one).toEqual([['14'], 'recent']);
    expect(seenCards()).toEqual([]);
    expect([...document.querySelectorAll<HTMLElement>('[data-flow-group="day"]')].every((group) => group.hidden)).toBe(true);
    await flow('mine-cutter', [], [day('later'), day('all'), click('[data-flow-screen]')]);
    expect(seenCards()).toEqual(['14', '6']);
  });

  it('오늘 끝낸 장 수와 빈 화면 글도 고른 날에 맞춘다', async () => {
    const add: Step = () => {
      const box = document.createElement('div');
      box.innerHTML = '<p data-flow-empty hidden>없음</p><section data-flow-done><b data-flow-done-n>1</b><i data-pp-card data-day="recent"></i></section>';
      document.querySelectorAll('[data-flow-done], [data-flow-empty]').forEach((node) => node.remove());
      document.querySelector('[data-flow-screen]')?.append(box);
    };
    const shown: unknown[] = [];
    const look: Step = () => { shown.push([textOf('[data-flow-done-n]'), document.querySelector<HTMLElement>('[data-flow-empty]')?.hidden]); };
    await flow('mine-cutter', [], [add, day('recent'), look, day('later'), look]);
    expect(shown.slice(-2)).toEqual([['1', true], ['0', false]]);
  });
});

describe('내 공정을 다시 받는다', () => {
  const finish = [press('14/1', 'done'), run];
  const done = saved('14/1', 'done', [{ ...ME, done: true }]);

  it('끝내면 다시 받아 끼우고, 고른 날과 숫자를 맞춘다', async () => {
    const seen = await flow('mine-cutter', [done, after()], [day('recent'), ...finish]);
    expect(urls(seen).slice(1)).toEqual([HOME]);
    expect([countOf('mine'), pressed(), seenCards()]).toEqual(['1', 'recent', []]);
  });

  it('고른 날이 없어졌으면 [전체]로 돌아간다', async () => {
    await flow('mine-cutter', [after((home) => { home.querySelector('[data-flow-day="recent"]')?.remove(); })], [day('recent'), reload]);
    expect([pressed(), seenCards()]).toEqual(['all', ['6']]);
  });

  it.each<[string, Answer]>([['거절', refuse()], ['끊김', 'cut'], ['빈 답', [200, '']], ['다른 화면', [200, '<p>로그인</p>']]])('못 받으면 그대로 둔다: %s', async (_name, answer) => {
    await flow('mine-cutter', [answer], [reload]);
    expect(seenCards()).toEqual(['14', '6']);
  });

  it('받는 중에 여러 번 부르면 끝난 뒤 한 번만 더 받는다', async () => {
    const seen = await flow('mine-cutter', [refuse(), after()], [reload], { before: whileLoading(() => { reload(); reload(); }) });
    expect(urls(seen)).toEqual([HOME, HOME]);
    expect(seenCards()).toEqual(['6']);
  });

  it('확인 창이 열려 있으면 닫은 뒤에 바꾼다', async () => {
    let waiting: string[] = [];
    await flow('mine-cutter', [after()], [press('14/1', 'done'), reload, wait(1000), () => { waiting = seenCards(); }, close, wait(400)]);
    expect([waiting, seenCards()]).toEqual([['14', '6'], ['6']]);
  });

  it('크게 보기가 열려 있어도 닫은 뒤에 바꾼다', async () => {
    let waiting: string[] = [];
    const show = (open: boolean): Step => () => { (document.querySelector('[data-pp-viewer]') as HTMLElement).hidden = !open; };
    await flow('mine-cutter', [after()], [show(true), reload, wait(1000), () => { waiting = seenCards(); }, show(false), wait(400)]);
    expect([waiting, seenCards()]).toEqual([['14', '6'], ['6']]);
  });

  it('기다리거나 받는 사이 화면을 떠나면 바꾸지 않는다', async () => {
    const waited = await flow('mine-cutter', [], [press('14/1', 'done'), reload, goAway, wait(2000)]);
    expect(urls(waited)).toEqual([]);
    const loading = await flow('mine-cutter', [after()], [reload], { before: whileLoading(goAway) });
    expect(urls(loading)).toEqual([HOME]);
    expect(document.querySelector('[data-foms-prod-home]')).toBeNull();
  });
});

describe('30초마다 받아 온 표시', () => {
  it('내 것이 아니게 된 도면과 새로 받은 도면이면 다시 받는다', async () => {
    const lost = await flow('mine-cutter', [heard('14/1', 'need', [MATE]), after()], [sync]);
    expect(urls(lost).slice(1)).toEqual([HOME]);
    const given = await flow('mine-cutter', [heard('77/1', 'need', [ME]), after(), heard('78/1', 'done')], [sync, sync]);
    expect(urls(given).slice(1, 2)).toEqual([HOME]);
    expect(urls(given)).toHaveLength(3);
  });

  it('여전히 내 것이거나 끝낸 채로면 그대로 둔다', async () => {
    const both = [{ ...ME }, { ...MATE }];
    const putDone: Step = () => {
      const box = document.createElement('div');
      box.setAttribute('data-flow-done', '');
      const card = cardOf('6/1');
      card.replaceWith(box);
      box.append(card);
    };
    const mineDone = heard('6/1', 'done', [{ ...ME, done: true }]);
    const seen = await flow('mine-cutter', [heard('14/1', 'need', both), mineDone, heard('6/1', 'none'), after()], [putDone, sync, sync, sync]);
    expect(urls(seen).map((url) => url === HOME)).toEqual([false, false, false, true]);
  });

  it('[작업 중]은 카드가 바뀌면 다시 받는다', async () => {
    const seen = await flow('crew-lead', [heard('1/2', 'done'), pageAnswer('crew-lead')], [sync]);
    expect(urls(seen).slice(1)).toEqual([HOME]);
  });
});

describe('날짜 판을 다시 받는다', () => {
  const fresh = pageAnswer('board-cutter', (home) => { home.querySelector('[data-foms-home-daypane]')?.setAttribute('data-again', '1'); });
  const again = (): boolean => document.querySelector('[data-again]') !== null;
  const other: Step = () => { document.querySelector('[data-foms-home-daypane]')?.insertAdjacentHTML('afterend', '<div data-foms-home-daypane="2026-12-18"></div>'); };

  it('받아 둔 다른 날의 판은 버린다', async () => {
    const seen = await flow('board-cutter', [fresh, refuse()], [other, reload]);
    expect(urls(seen)[0]).toBe(DAY);
    expect([again(), document.querySelectorAll('[data-foms-home-daypane]').length]).toEqual([true, 1]);
  });

  it('다른 날이 오거나 판이 없는 답이면 그대로 둔다', async () => {
    await flow('board-cutter', [fresh], [reload], { day: '2026-12-18' });
    expect(again()).toBe(false);
    const seen = await flow('board-cutter', [[200, '<p>로그인</p>']], [other, reload]);
    expect(urls(seen)).toEqual([DAY]);
    expect(document.querySelectorAll('[data-foms-home-daypane]')).toHaveLength(2);
  });
});

describe('파트가 섞인 화면은 카드의 파트 이름을 쓴다', () => {
  it('확인 창의 글', async () => {
    await flow('crew-lead', [], [press('29/1', 'check')]);
    expect(modalText()).toContain('조립');
    expect(modalText()).not.toContain('재단');
    await flow('crew-lead', [], [press('1/2', 'check')]);
    expect(modalText()).toContain('재단');
  });

  it('거절당한 뒤 지금 상태를 적은 글', async () => {
    const lost: Answer = [409, { success: false, error: '그사이 바뀌었어요', data: { mark: { order_id: 29, part: 'assemble', state: 'done', done_by_name: '시험조립', crew: { me: 'none', done: '시험조립' } } } }];
    await flow('crew-lead', [lost], [press('29/1', 'check'), run]);
    expect(modalText()).toContain('조립');
    expect(modalText()).not.toContain('재단');
  });

  it('다시 그린 단추의 글', async () => {
    let drawn = '';
    const look: Step = () => { drawn = cardOf('29/1').querySelector('[data-pp-actbox]')?.textContent ?? ''; };
    await flow('crew-lead', [heard('29/1', 'none', [], { part: 'assemble' }), refuse()], [sync, look]);
    expect(drawn).toContain('조립');
    expect(drawn).not.toContain('재단');
  });

  it('파트가 하나인 판은 고치지 않는다', async () => {
    await flow('board-cutter', [], [press('2/2', 'take')]);
    expect(modalText()).toContain('재단');
  });
});
