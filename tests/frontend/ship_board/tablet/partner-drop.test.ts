import { afterEach, describe, expect, test, vi } from 'vitest';
import type { Watch } from '../watched';
import { useHandClock } from '../watched';
import { play, screenWith, swap, tellSwapped } from './bar-scenes';
import { key, tap } from './scenes';

useHandClock();
afterEach(() => {
  document.documentElement.removeAttribute('data-foms-ui-zoom');
  Reflect.deleteProperty(window, 'fomsUiZoom');
});

const TOGGLE = '[data-prb-drop-toggle]';

/** 재어 보이는 자리. 위 줄의 아래 끝과 화면의 왼쪽 · 위 · 너비. */
function measureAs(barBottom: number, left = 30, width = 1200): void {
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function rect(this: Element) {
    return this.matches('.foms-ship-pcbar') ? new DOMRect(left, barBottom - 60, width, 60) : new DOMRect(left, 45, width, 900);
  });
}

function zoomTo(zoom: number): void {
  document.documentElement.setAttribute('data-foms-ui-zoom', String(zoom));
  Object.assign(window, { fomsUiZoom: () => zoom });
}

function noteDrawer(watch: Watch): void {
  const { classList, style } = watch.find('.erp-dashboard-shipment');
  watch.note('서랍', classList.contains('is-prb-drop-open'), watch.find(TOGGLE).getAttribute('aria-expanded'),
    ...['top', 'left', 'width'].map((side) => style.getPropertyValue(`--prb-drop-${side}`)));
}
const drawers = (calls: unknown[][]): unknown[][] => calls.filter(([name]) => name === '서랍').map(([, ...seen]) => seen);
const isOpen = (calls: unknown[][]): unknown[] => drawers(calls).map(([open]) => open);

/** 연 뒤에 한 일로 서랍이 닫혔는지 본다. */
async function openThen(act: (watch: Watch) => Promise<void>): Promise<unknown[]> {
  const { calls } = await play(async (watch) => {
    await tap(watch, TOGGLE);
    noteDrawer(watch);
    await act(watch);
    noteDrawer(watch);
  });
  return isOpen(calls);
}

describe('여닫기', () => {
  test('화면을 열 때는 닫혀 있고, 단추를 누를 때마다 여닫힌다', async () => {
    measureAs(130);
    const { calls } = await play(async (watch) => {
      noteDrawer(watch);
      await tap(watch, TOGGLE);
      noteDrawer(watch);
      await tap(watch, TOGGLE);
      noteDrawer(watch);
    });
    expect(drawers(calls)).toEqual([
      [false, 'false', '', '', ''], [true, 'true', '130px', '30px', '1200px'], [false, 'false', '130px', '30px', '1200px'],
    ]);
  });

  test.each(['[data-prb-drop-scrim]', '[data-prb-drop-close]'])('%s 를 누르면 닫힌다', async (selector) => {
    expect(await openThen((watch) => tap(watch, selector))).toEqual([true, false]);
  });

  test.each(['#in-board', '#outside'])('%s 를 누르면 그대로 열려 있다', async (selector) => {
    expect(await openThen((watch) => tap(watch, selector))).toEqual([true, true]);
  });

  test('Esc 로 닫히고, 다른 글쇠로는 닫히지 않는다', async () => {
    expect(await openThen((watch) => key(watch, 'Enter'))).toEqual([true, true]);
    expect(await openThen((watch) => key(watch, 'Escape'))).toEqual([true, false]);
  });

  test('시공일 정하기 창이 Esc 로 먼저 닫히면 서랍은 다음 Esc 에 닫힌다', async () => {
    const { calls } = await play(async (watch) => {
      await tap(watch, TOGGLE);
      const pop = document.createElement('div');
      pop.id = 'prb-pop';
      document.body.append(pop);
      document.addEventListener('keydown', () => pop.remove(), { once: true });
      await key(watch, 'Escape');
      noteDrawer(watch);
      await key(watch, 'Escape');
      noteDrawer(watch);
    });
    expect(isOpen(calls)).toEqual([true, false]);
  });

  test.each([undefined, { source: 'tablet-sheet' }])('조각이 새로 들어오면(%o) 닫힌다', async (detail) => {
    expect(await openThen((watch) => watch.step(() => { tellSwapped(detail); }))).toEqual([true, false]);
  });
});

describe('자리', () => {
  test.each([0.8, 1.25])('화면 배율이 %s 이면 잰 값을 배율로 나눈다', async (zoom) => {
    zoomTo(zoom);
    measureAs(130);
    const { calls } = await play(async (watch) => {
      await tap(watch, TOGGLE);
      noteDrawer(watch);
    });
    expect(drawers(calls)).toEqual([[true, 'true', `${130 / zoom}px`, `${30 / zoom}px`, `${1200 / zoom}px`]]);
  });

  test('위 줄이 화면 위로 올라갔으면 맨 위에 붙는다', async () => {
    measureAs(-20);
    const { calls } = await play(async (watch) => {
      await tap(watch, TOGGLE);
      noteDrawer(watch);
    });
    expect(drawers(calls)[0]?.[2]).toBe('0px');
  });

  test('위 줄이 없으면 화면의 위 끝에 맞춘다', async () => {
    measureAs(130);
    const { calls } = await play(async (watch) => {
      await tap(watch, TOGGLE);
      noteDrawer(watch);
    }, { markup: `<button type="button" data-prb-drop-toggle>협력사 희망 2</button>` });
    expect(drawers(calls)[0]?.[2]).toBe('45px');
  });

  test('창 크기가 바뀌면 열린 서랍만 자리를 다시 잡는다', async () => {
    const { calls } = await play(async (watch) => {
      measureAs(130);
      await tap(watch, TOGGLE);
      measureAs(90, 10, 1000);
      await watch.step(() => { window.dispatchEvent(new Event('resize')); });
      noteDrawer(watch);
      await tap(watch, TOGGLE);
      measureAs(50, 5, 500);
      await watch.step(() => { window.dispatchEvent(new Event('resize')); });
      noteDrawer(watch);
    });
    expect(drawers(calls)).toEqual([[true, 'true', '90px', '10px', '1000px'], [false, 'false', '90px', '10px', '1000px']]);
  });
});

test('화면을 다시 받으면 닫힌 채로 시작하고, 한 번 누르면 한 번만 열린다', async () => {
  const { calls } = await play(async (watch) => {
    await tap(watch, TOGGLE);
    await watch.step(() => swap(screenWith()));
    noteDrawer(watch);
    await tap(watch, TOGGLE);
    noteDrawer(watch);
  });
  expect(isOpen(calls)).toEqual([false, true]);
});
