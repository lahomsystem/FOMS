/** 계산기 높이 맞추기와 나가기 전 붙잡기를 옛 화면과 새 화면에서 똑같이 일으켜 견준다. */

import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { EstimateItem } from '../../../../frontend/estimate/base/types';
import { openNewPage, openOldPage, type OldPage, type Page } from '../twin/page';

const kept: EstimateItem[] = [{ id: 'est_1', productName: '옷방', basePrice: 500000, additionalPrice: 0, options: [] }];

let old: OldPage;
let fresh: Page;
let frames: FrameRequestCallback[];
let undo: (() => void)[];

beforeEach(async () => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  vi.spyOn(console, 'log').mockImplementation(() => undefined);
  frames = [];
  vi.stubGlobal('requestAnimationFrame', (run: FrameRequestCallback) => frames.push(run));
  old = await openOldPage();
  fresh = openNewPage();
  undo = [];
  const listenOn = window.addEventListener.bind(window);
  // 창은 시험끼리 함께 쓰므로 단 듣기를 시험이 끝날 때 떼어 낸다.
  vi.spyOn(window, 'addEventListener').mockImplementation((name: string, run: any, options?: any) => {
    listenOn(name, run, options);
    undo.push(() => window.removeEventListener(name, run, options));
  });
  vi.resetModules();
});

afterEach(() => {
  undo.forEach((stop) => stop());
  document.documentElement.removeAttribute('data-foms-ui-zoom');
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

const load = () => import('../../../../frontend/estimate/page/layout');

/** 창 크기 · 배율 · 계산기 윗자리를 정한다. 옛 화면의 배율은 머리글 스크립트가 내주던 함수다. */
function place(page: Page, width: number, height: number, top: number, zoom: number): void {
  Object.defineProperty(page.window, 'innerWidth', { value: width, configurable: true });
  Object.defineProperty(page.window, 'innerHeight', { value: height, configurable: true });
  page.document.querySelector('.wdcalculator-shell')!.getBoundingClientRect = () => ({ top }) as DOMRect;
  if (page === old) old.names.fomsUiZoom = () => zoom;
  else document.documentElement.setAttribute('data-foms-ui-zoom', String(zoom));
}

/** 부탁한 것을 다음 그리기에서 모두 돌리고, 몇 번 부탁했는지 돌려준다. */
function draw(): number {
  const asked = frames.splice(0);
  asked.forEach((run) => run(0));
  return asked.length;
}

const height = (page: Page) =>
  page.document.querySelector<HTMLElement>('.wdcalculator-container')!.style.getPropertyValue('--wdcalculator-shell-height');

it('창 크기와 화면 배율에 맞춰 같은 높이를 준다', async () => {
  const { requestLayoutSync } = await load();
  draw();
  const heights: string[] = [];
  for (const [width, tall, top, zoom] of [
    [1440, 900, 120.4, 1], [1440, 900, 120.4, 0.8], [1440, 900, 80, 1.25], [992, 700, 50, 1], [1440, 500, 120, 1], [1440, 1080, -300, 1],
    [991, 900, 120, 1], [390, 844, 60, 1], [1200, 1000, 10, 1],
  ] as const) {
    for (const page of [old, fresh]) place(page, width, tall, top, zoom);
    old.names.requestWdCalculatorLayoutSync();
    requestLayoutSync();
    expect(draw()).toBe(2);
    expect(height(fresh), `${width} ${tall} ${top} ${zoom}`).toBe(height(old));
    heights.push(height(fresh));
  }
  expect(heights).toEqual(['763px', '954px', '643px', '634px', '520px', '1364px', '', '', '974px']);
});

it('켤 때와 창 크기가 바뀔 때, 다 실렸을 때 한 번씩 맞춘다', async () => {
  const { startLayoutSync } = await load();
  draw();
  startLayoutSync();
  expect(draw()).toBe(1);
  for (const name of ['resize', 'load']) {
    const asked = [old, fresh].map((page) => {
      page.window.dispatchEvent(new (page.window as any).Event(name));
      return draw();
    });
    expect(asked, name).toEqual([1, 1]);
  }
});

it('계산기가 없는 화면에서는 아무 일도 하지 않는다', async () => {
  const { requestLayoutSync } = await load();
  fresh.document.querySelector('.wdcalculator-shell')!.remove();
  requestLayoutSync();
  draw();
  expect(height(fresh)).toBe('');
});

it('담아 둔 견적이 있을 때만 나가기 전에 붙잡고 같은 글을 준다', async () => {
  const { startUnsavedGuard } = await load();
  const state = await import('../../../../frontend/estimate/state');
  startUnsavedGuard();
  const leave = (page: Page) => {
    const event = new (page.window as any).Event('beforeunload', { cancelable: true });
    Object.defineProperty(event, 'returnValue', { value: '', writable: true });
    page.window.dispatchEvent(event);
    return { held: event.defaultPrevented, text: event.returnValue };
  };
  expect(leave(fresh)).toEqual({ held: false, text: '' });
  expect(leave(fresh)).toEqual(leave(old));
  old.names.WdCalculatorEstimatesState.setEstimates(kept);
  state.setEstimates(kept);
  expect(leave(fresh)).toEqual({ held: true, text: '작성 중인 견적이 저장되지 않았습니다. 페이지를 떠나면 내용이 사라집니다.' });
  expect(leave(fresh)).toEqual(leave(old));
});
