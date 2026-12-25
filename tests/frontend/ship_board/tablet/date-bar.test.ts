import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import type { Watch } from '../watched';
import { useHandClock } from '../watched';
import { dayStrip, play, screenWith, swap } from './bar-scenes';
import { key, tap } from './scenes';

useHandClock();

const TRACK = '[data-ship-days-track]';
const BEFORE = '[data-ship-days-nav="-1"]';
const AFTER = '[data-ship-days-nav="1"]';
const FIND = '[data-ship-search-toggle]';
const MORE = '[data-ship-more-toggle]';

/** 날짜 단추 너비 50, 보이는 너비 350. 첫 단추는 왼쪽 끝에서 12 떨어져 있다. */
const DAY = 50;
const SEEN = 350;
const layout = { dayRect: DAY, gap: '0px' };

function fake(name: string, get: (element: Element) => number): void {
  Object.defineProperty(HTMLElement.prototype, name, { configurable: true, get(this: Element) { return get(this); } });
}

beforeEach(() => {
  Object.assign(layout, { dayRect: DAY, gap: '0px' });
  fake('offsetLeft', (element) => (element.matches('.foms-ship-day') ? 12 + Number(element.getAttribute('data-at')) * DAY : 0));
  fake('clientWidth', (element) => (element.matches(TRACK) ? SEEN : 0));
  fake('scrollWidth', (element) => (element.matches(TRACK) ? element.children.length * DAY : 0));
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(() => new DOMRect(0, 0, layout.dayRect, 40));
  vi.spyOn(window, 'getComputedStyle').mockImplementation(() => ({ columnGap: layout.gap }) as CSSStyleDeclaration);
});
afterEach(() => { for (const name of ['offsetLeft', 'clientWidth', 'scrollWidth']) Reflect.deleteProperty(HTMLElement.prototype, name); });

/** 띠가 밀린 만큼과 앞 · 뒤 단추가 꺼졌는지. */
function noteStrip(watch: Watch): void {
  watch.note('띠', watch.find(TRACK).scrollLeft, watch.find(BEFORE).hasAttribute('disabled'), watch.find(AFTER).hasAttribute('disabled'));
}
const strips = (calls: unknown[][]): unknown[][] => calls.filter(([name]) => name === '띠').map(([, ...seen]) => seen);

/** 띠를 그만큼 굴린다. */
const scrollTo = (watch: Watch, left: number): Promise<void> => watch.step(() => {
  const track = watch.find(TRACK);
  track.scrollLeft = left;
  track.dispatchEvent(new Event('scroll'));
});

/** 넘기기 단추가 띠에 부탁한 것을 적는다. */
function catchTurns(watch: Watch): void {
  watch.find(TRACK).scrollBy = (...how: unknown[]) => watch.note('넘김', ...how);
}
const turns = (calls: unknown[][]): unknown[] => calls.filter(([name]) => name === '넘김').map(([, how]) => how);

describe('날짜 띠', () => {
  test.each([
    ['고른 날 없음', 21, -1, [0, true, false]],
    ['첫날', 21, 0, [0, true, false]],
    ['일곱째 날', 21, 6, [0, true, false]],
    ['여덟째 날', 21, 7, [350, false, false]],
    ['열넷째 날', 21, 13, [350, false, false]],
    ['마지막 날', 21, 20, [700, false, true]],
    ['이레뿐', 7, 3, [0, true, true]],
    ['날이 없음', 0, -1, [0, true, true]],
  ])('%s: 고른 날이 든 이레를 보인다', async (_, count, selected, seen) => {
    const { calls } = await play(async (watch) => { noteStrip(watch); }, { markup: screenWith(dayStrip(count, selected)) });
    expect(strips(calls)).toEqual([seen]);
  });

  test('끝에서 1 안쪽이면 단추를 끄고, 그보다 멀면 켠다', async () => {
    const { calls } = await play(async (watch) => {
      for (const left of [1, 2, 348, 349]) {
        await scrollTo(watch, left);
        noteStrip(watch);
      }
    });
    expect(strips(calls)).toEqual([[1, true, false], [2, false, false], [348, false, false], [349, false, true]]);
  });

  test('다른 자리를 굴리면 단추를 다시 보지 않는다', async () => {
    const { calls } = await play(async (watch) => {
      watch.find(TRACK).scrollLeft = 350;
      await watch.step(() => { watch.find('#outside').dispatchEvent(new Event('scroll')); document.dispatchEvent(new Event('scroll')); });
      noteStrip(watch);
    });
    expect(strips(calls)).toEqual([[350, true, false]]);
  });

  test('창 크기가 바뀌면 밀린 자리는 두고 단추만 다시 본다', async () => {
    const { calls } = await play(async (watch) => {
      watch.find(TRACK).scrollLeft = 200;
      await watch.step(() => { window.dispatchEvent(new Event('resize')); });
      noteStrip(watch);
    });
    expect(strips(calls)).toEqual([[200, false, false]]);
  });

  test.each([
    ['틈 없음', DAY, 'normal', 350],
    ['틈 6', DAY, '6px', 392],
    ['화면 배율 1.25', DAY * 1.25, '6px', 479.5],
    ['화면 배율 0.8', DAY * 0.8, '6px', 322],
  ])('%s: 한 번에 이레만큼 부드럽게 넘긴다', async (_, dayRect, gap, left) => {
    Object.assign(layout, { dayRect, gap });
    const { calls } = await play(async (watch) => {
      await scrollTo(watch, 175);
      catchTurns(watch);
      await tap(watch, AFTER);
      await tap(watch, BEFORE);
    });
    expect(turns(calls)).toEqual([{ left, behavior: 'smooth' }, { left: -left, behavior: 'smooth' }]);
  });

  test('날이 없으면 넘겨도 제자리다', async () => {
    const { calls } = await play(async (watch) => {
      catchTurns(watch);
      watch.find(AFTER).removeAttribute('disabled');
      await tap(watch, AFTER);
    }, { markup: screenWith(dayStrip(0)) });
    expect(turns(calls)).toEqual([{ left: 0, behavior: 'smooth' }]);
  });
});

describe('검색칸과 더보기 창', () => {
  /** 열린 창, 단추 표시, 커서가 있는 곳. */
  const notePops = (watch: Watch): void => watch.note('창',
    [...document.querySelectorAll('[data-ship-pop].is-open')].map((pop) => (pop.matches('[data-ship-find]') ? '검색' : '더보기')).join(),
    watch.find(FIND).getAttribute('aria-expanded'), watch.find(MORE).getAttribute('aria-expanded'),
    document.activeElement?.className || document.activeElement?.textContent.trim().slice(0, 3));
  const pops = (calls: unknown[][]): unknown[] => calls.filter(([name]) => name === '창').map(([, open]) => open);
  const lastPop = (calls: unknown[][]): unknown[] | undefined => calls.filter(([name]) => name === '창').slice(-1)[0]?.slice(1);

  async function pressAll(selectors: string[], leftBehind: string[] = []): Promise<unknown[][]> {
    const { calls } = await play(async (watch) => {
      for (const selector of selectors) {
        await tap(watch, selector);
        notePops(watch);
      }
    }, { leftBehind });
    return calls;
  }

  test('검색을 누르면 열고 커서를 두고, 다시 누르면 닫는다', async () => {
    const calls = await pressAll([FIND, FIND]);
    expect(calls.filter(([name]) => name === '창')[0]).toEqual(['창', '검색', 'true', 'false', 'foms-ship-pcbar__filter-q']);
    expect(pops(calls)).toEqual(['검색', '']);
  });

  test('하나를 열면 다른 하나는 닫힌다', async () => {
    const calls = await pressAll([FIND, MORE, FIND]);
    expect(pops(calls)).toEqual(['검색', '더보기', '검색']);
    expect(lastPop(calls)).toEqual(['검색', 'true', 'false', 'foms-ship-pcbar__filter-q']);
  });

  test.each([
    ['창 안의 글', '#in-menu', '더보기'],
    ['남은 자수', '[data-ship-cap-toggle]', ''],
    ['이미지 저장', '.js-shipment-export-trigger', ''],
    ['바깥', '#outside', ''],
    ['날짜 넘기기', AFTER, '더보기'],
  ])('더보기를 열고 %s 누르기', async (_, selector, open) => {
    expect(pops(await pressAll([MORE, selector]))).toEqual(['더보기', open]);
  });

  test('Esc 로 닫고 커서를 단추로 돌려준다. 다른 글쇠와 닫힌 창에는 아무 일도 없다', async () => {
    const { calls } = await play(async (watch) => {
      await key(watch, 'Escape');
      notePops(watch);
      await tap(watch, FIND);
      await key(watch, 'a');
      notePops(watch);
      await key(watch, 'Escape');
      notePops(watch);
    });
    expect(pops(calls)).toEqual(['', '검색', '']);
    expect(lastPop(calls)).toEqual(['', 'false', 'false', '검색']);
  });

  test('시공 화면을 들렀다 와 옛 날짜 띠 스크립트가 남은 탭에서도 한 번 누르면 한 번만 바뀐다', async () => {
    const calls = await pressAll([MORE, MORE, FIND], ['static/js/shipment/tablet-ship-datebar.js']);
    expect(pops(calls)).toEqual(['더보기', '', '검색']);
  });
});

test('화면을 다시 받으면 고른 날을 다시 보이고, 한 번 누르면 한 번만 바뀐다', async () => {
  const { calls } = await play(async (watch) => {
    await watch.step(() => swap(screenWith(dayStrip(21, 8))));
    noteStrip(watch);
    catchTurns(watch);
    await tap(watch, AFTER);
    await tap(watch, MORE);
    watch.note('더보기', watch.find(MORE).getAttribute('aria-expanded'));
  });
  expect(strips(calls)).toEqual([[350, false, false]]);
  expect(turns(calls)).toHaveLength(1);
  expect(calls).toContainEqual(['더보기', 'true']);
});
