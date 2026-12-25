import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest';
import { board, cardOf, close, mark, ME, press, run, saved } from './board-parts-scene';
import { type Answer, click, ok, refuse, type Seen, sentOf, type Step, wait } from './home-screen';

/** 화면에서 카드 그림이 있는 자리. 시험 브라우저는 칸 크기를 재지 않아 정해 준다. */
let bottom = 500;
let width = 300;
const layout = (): void => {
  bottom = 500;
  width = 300;
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(() => (
    { left: 100, top: bottom - 200, right: 100 + width, bottom, width, height: 200 } as DOMRect));
};
/** 숨은 칸이면 `null` 이다. 시험 브라우저에는 이 값이 없다. */
beforeAll(() => {
  Object.defineProperty(HTMLElement.prototype, 'offsetParent', {
    configurable: true,
    get(this: HTMLElement) { return this.isConnected && !this.closest('[hidden], [data-pp-awaybox]') ? document.body : null; },
  });
});
afterAll(() => { Reflect.deleteProperty(HTMLElement.prototype, 'offsetParent'); });
const status = (): HTMLElement => {
  const box = document.querySelector<HTMLElement>('[data-foms-home-status]');
  if (!box) throw new Error('알림 칸이 없습니다.');
  return box;
};
const at = (name: string): string => status().style.getPropertyValue(`--pp-near-${name}`);
const has = (name: string): boolean => status().classList.contains(name);
const near = (answers: Answer[], steps: Step[], page = 'board-lead', set?: () => void): Promise<Seen> => (
  board(page, answers, steps, { before: () => { layout(); set?.(); } }));
const basic = saved('1/3', 'basic');
const done = [press('1/3', 'basic'), run];

describe('알림 글을 누른 카드 가까이에 띄운다', () => {
  it('카드 그림 아래쪽에 띄웠다가 6초 뒤 숨긴다', async () => {
    let first: unknown[] = [];
    await near([basic], [...done, () => { first = [at('x'), at('y'), at('w'), has('is-near'), has('is-below'), has('is-out')]; }, wait(5900),
      () => { first.push(has('is-out')); }, wait(200)]);
    expect(first).toEqual(['250px', '492px', '288px', true, false, false, false]);
    expect(has('is-out')).toBe(true);
    expect(status().textContent).not.toBe('');
  });

  it('화면 밖으로 나가지 않게 하고 좁은 칸도 읽을 수 있게 넓힌다', async () => {
    await near([basic], [press('1/3', 'basic'), () => { bottom = 50; width = 120; }, run]);
    expect([at('y'), at('w')]).toEqual(['170px', '240px']);
    await near([basic], [press('1/3', 'basic'), () => { bottom = 5000; }, run]);
    expect(at('y')).toBe(`${window.innerHeight - 16}px`);
  });

  it('화면을 키워 쓰면 그 배율로 나눈다', async () => {
    const page = document.documentElement;
    page.setAttribute('data-foms-ui-zoom', '1.25');
    await near([basic], done, 'board-lead', () => {
      vi.stubGlobal('fomsUiZoom', () => parseFloat(page.getAttribute('data-foms-ui-zoom') ?? ''));
    });
    page.removeAttribute('data-foms-ui-zoom');
    expect(at('x')).toBe('200px');
  });

  it('판 머리 단추를 눌렀으면 단추 아래에, 단추가 숨었으면 있던 자리에 띄운다', async () => {
    const all = ['2/2', '1/3', '29/2', '2/1'].map((spot) => mark(spot, 'basic'));
    const bulk = click('[data-pp-act="bulk"]');
    await near([ok({ applied: all.slice(0, 1) })], [bulk, run]);
    expect([has('is-below'), at('y')]).toEqual([true, '508px']);
    await near([ok({ applied: all })], [bulk, () => {
      vi.stubGlobal('scrollY', 100);
      vi.stubGlobal('scrollX', 20);
    }, run]);
    expect([has('is-below'), at('x'), at('y')]).toEqual([true, '230px', '408px']);
  });
});

describe('카드 가까이에 띄우지 않을 때', () => {
  it('누른 카드가 사라졌으면 아래 가운데에 두고 6초 뒤 숨긴다', async () => {
    let seen: boolean[] = [];
    const hide: Step = () => { cardOf('1/3').querySelector('.pp-img')?.setAttribute('hidden', ''); };
    await near([basic], [press('1/3', 'basic'), hide, run, () => { seen = [has('is-near'), has('is-out')]; }, wait(6100)]);
    expect(seen).toEqual([false, false]);
    expect(has('is-out')).toBe(true);
  });

  it('띄운 뒤에 카드가 사라져도 아래 가운데로 옮긴다', async () => {
    let seen: boolean[] = [];
    await near([basic], [...done, () => { document.querySelector('[data-pp-pane]')?.append('다른 카드'); }, () => { seen = [has('is-near')]; },
      () => { cardOf('1/3').remove(); }]);
    expect(seen).toEqual([true]);
    expect(has('is-near')).toBe(false);
  });

  it('띄운 동안 다른 카드를 누르면 새로 누른 카드가 사라질 때 옮긴다', async () => {
    const seen: boolean[] = [];
    const look: Step = () => { seen.push(has('is-near')); };
    await near([basic], [...done, press('2/1', 'basic'), close, () => { cardOf('1/3').remove(); }, look, () => { cardOf('2/1').remove(); }, look]);
    expect(seen.slice(-2)).toEqual([true, false]);
    expect(seen.slice(0, 2)).toEqual([true, false]);
  });

  it('화면을 떠나면 옛 알림 칸을 더 건드리지 않는다', async () => {
    let old: HTMLElement | null = null;
    await near([basic], [...done, () => {
      old = status();
      document.body.innerHTML = '<main></main>';
      document.dispatchEvent(new Event('foms:main-content-swapped'));
    }, wait(6100)]);
    expect((old as HTMLElement | null)?.className).toContain('is-near');
    expect((old as HTMLElement | null)?.className).not.toContain('is-out');
  });

  it('다른 곳이 알림 글을 바꾸면 자리를 풀고 그 글은 숨기지 않는다', async () => {
    await near([basic], [...done, () => { status().textContent = '도면 수정을 요청했어요'; }, () => { cardOf('1/3').remove(); }, wait(6100)]);
    expect([has('is-near'), has('is-out')]).toEqual([false, false]);
  });

  it('크게 보는 중이거나 칸 크기를 모르거나 띄울 글이 없으면 자리를 잡지 않는다', async () => {
    const open: Step = () => { document.querySelector<HTMLElement>('[data-pp-viewer]')?.removeAttribute('hidden'); };
    await near([basic], [press('1/3', 'basic'), open, run]);
    expect(has('is-near')).toBe(false);
    await near([basic], [press('1/3', 'basic'), () => { width = 0; }, run]);
    expect(has('is-near')).toBe(false);
    await near([ok({ applied: [] })], [click('[data-pp-act="bulk"]'), run]);
    expect(has('is-near')).toBe(false);
  });

  it('아무 카드도 누르지 않았거나 저장이 거절되면 그대로 둔다', async () => {
    const say: Step = () => {
      status().textContent = '알림';
      (window as unknown as { FomsPartsNear: (box: Element) => void }).FomsPartsNear(status());
    };
    await near([refuse()], [say, ...done]);
    expect(has('is-near')).toBe(false);
  });

  it('잇달아 저장하면 뒤 글을 처음부터 6초 동안 띄운다', async () => {
    let seen: boolean[] = [];
    const sent = await near([basic, ok({}), saved('2/1', 'basic', [ME]), ok({})], [...done, wait(4000), press('2/1', 'basic'), run, wait(4000), () => { seen = [has('is-out')]; }, wait(2100)]);
    expect(sentOf(sent).map((one) => (one as unknown[])[0])).toEqual(['POST', 'GET', 'POST', 'GET']);
    expect([...seen, has('is-out')]).toEqual([false, true]);
  });
});
