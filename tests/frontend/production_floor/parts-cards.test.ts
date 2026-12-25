import { describe, expect, it } from 'vitest';
import { board, cardOf, keyOf, mark, MATE, ME, modalHidden, press, run, saved, statusText } from './board-parts-scene';
import { changed, key, type Seen, sentOf, type Step, together } from './home-screen';

type Cards = Record<'apply' | 'find' | 'held' | 'render' | 'block', (...all: unknown[]) => unknown>;
const cards = (): Cards => (window as unknown as { FomsPartsCards: Cards }).FomsPartsCards;
const apply = (spot: string, state: string, people?: Parameters<typeof mark>[2], more?: Record<string, unknown>): Step => (
  () => { cards().apply(cardOf(spot), mark(spot, state, people, more)); });
const block = (spot: string, why: unknown): Step => () => { cards().block(cardOf(spot), why); };
const count = (name: string): string => document.querySelector(`[data-pp-count="${name}"]`)?.textContent ?? '';
const HOLD = { kind: 'hold', text: '보류', why: '보류 중인 주문이에요.' };

describe('30초마다 받은 표시로 카드를 고친다', () => {
  it('누가 무엇을 하는지에 따라 카드와 칸 숫자가 바뀐다', async () => {
    const seen = await board('board-cutter', [], [
      apply('1/3', 'need', [ME]), apply('1/3', 'need', [MATE]), apply('1/3', 'need', [{ ...ME, done: true }, MATE]),
      apply('1/3', 'done', [{ ...MATE, done: true }]), apply('1/3', 'done', [], { done_by_user_id: 13, done_by_name: '시험재단' }),
      apply('1/3', 'done', [{ ...MATE, done: true }], { basic_by_user_id: 13 }), apply('1/3', 'basic'), apply('1/3', 'hand'), apply('1/3', ''),
    ]);
    expect(changed(seen)).not.toContain(false);
    expect(count('unseen')).toBe('4');
  });

  it('카드나 표시가 없으면 아무 일도 하지 않는다', async () => {
    const seen = await board('board-cutter', [], [() => { cards().apply(null, mark('1/3', 'done')); cards().apply(cardOf('1/3'), null); }]);
    expect(changed(seen)).toEqual([false]);
  });

  it('반장 화면은 남의 도면도 센다', async () => {
    const seen = await board('board-lead', [], [apply('1/3', 'need', [MATE]), apply('1/3', 'done', [{ ...MATE, done: true }]), apply('2/1', 'basic')]);
    expect(changed(seen)).toEqual([true, true, true]);
    expect(count('need')).toBe('1');
    expect(count('done')).toBe('5');
  });

  it('다른 날짜 칸으로 간 도면은 칸 숫자를 바꾸지 않는다', async () => {
    let first = '';
    await board('board-assembler', [], [() => { first = count('done'); }, apply('1/1', 'done', [{ ...ME, done: true }])]);
    expect(count('done')).toBe(first);
  });

  it('한 장이 남으면 단추에서 "모두"를 뺀다', async () => {
    await board('board-cutter', [], [apply('2/2', 'basic'), apply('1/3', 'basic'), apply('29/2', 'basic')]);
    expect(count('unseen')).toBe('1');
    expect(document.querySelector<HTMLElement>('[data-pp-act="bulk"] [data-pp-all]')?.hidden ?? true).toBe(true);
    expect(document.querySelector('[data-pp-unseen-text]')?.textContent).toBe('안 본 도면 1장');
  });

  it('파트가 섞인 화면에서는 그 카드의 파트로 그린다', async () => {
    const seen = await board('crew-lead', [], [apply('29/1', 'done', [{ ...MATE, done: true }]), () => { cards().render(cardOf('1/1')); }]);
    expect(changed(seen)[0]).toBe(true);
    expect(cardOf('29/1').textContent).toContain('조립');
  });
});

describe('주문이 막히면 카드 단추를 바꾼다', () => {
  it('막히고 풀리는 대로 고치고, 같은 까닭이면 그대로 둔다', async () => {
    const seen = await board('board-cutter', [], [
      block('1/3', HOLD), block('1/3', HOLD), block('1/3', null), block('1/3', undefined),
      block('1/3', { kind: 'revise', text: '도면 고치는 중' }), block('1/3', { kind: 'stage', text: '생산 단계 아님', code: 'NOT_IN_PRODUCTION' }),
    ]);
    expect(changed(seen)).toEqual([true, false, true, false, true, true]);
    expect(count('unseen')).toBe('3');
    expect(cardOf('1/3').querySelector<HTMLElement>('[data-pp-req]')?.hidden).toBe(true);
  });
});

describe('다른 부품이 카드를 찾고 창에 있는지 묻는다', () => {
  const ask = (seen: unknown[]): Step => () => {
    seen.push([cards().find(1), cards().find('1', keyOf('1/3')), cards().find(99), cards().held(cardOf('1/3')), cards().held(cardOf('2/1'))]
      .map((found) => (Array.isArray(found) ? found.length : found)));
  };

  it('주문과 도면으로 찾는다', async () => {
    const said: unknown[] = [];
    await board('board-cutter', [], [ask(said), press('1/3', 'take'), ask(said)]);
    expect(said.slice(0, 2)).toEqual(said.slice(2));
    expect(said.slice(2)).toEqual([[3, 1, 0, false, false], [3, 1, 0, true, false]]);
  });
});

describe('화면마다 다른 점', () => {
  it('보기만 하는 사람은 눌러도 창이 뜨지 않고, 받은 표시는 그려진다', async () => {
    const seen = await board('board-viewer', [], [apply('1/3', 'need', [MATE]), key('Escape'), () => { document.querySelector<HTMLElement>('[data-key]')?.click(); }]);
    expect(changed(seen)[0]).toBe(true);
    expect(sentOf(seen)).toEqual([]);
    expect(document.querySelectorAll('[data-pp-act]')).toHaveLength(0);
  });

  it('검수 화면도 받은 표시를 그린다', async () => {
    const seen = await board('board-inspector', [], [apply('1/1', 'done', [{ ...MATE, done: true }]), block('1/2', HOLD)]);
    expect(changed(seen)).toEqual([true, true]);
  });

  it('영어 화면은 알림도 영어로 띄운다', async () => {
    const basic = await board('board-english', [saved('1/3', 'basic')], [press('1/3', 'basic'), run]);
    expect(changed(basic)).toEqual([true, true]);
    expect(statusText()).toMatch(/^[\x20-\x7e—·]+$/);
  });

  it('저장하는 사이 화면을 떠나면 새 화면을 건드리지 않는다', async () => {
    const leave = (): void => { document.body.innerHTML = '<main data-pp-modal hidden><p data-foms-home-status></p></main>'; };
    const seen: Seen = await board('board-cutter', [saved('1/3', 'need', [ME])], [press('1/3', 'take'), together(run, leave)]);
    expect(sentOf(seen)).toHaveLength(1);
    expect(modalHidden()).toBe(true);
    expect(statusText()).toBe('');
  });
});
