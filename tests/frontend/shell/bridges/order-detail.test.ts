/** 주문 상세 열기. */

import { afterEach, expect, it, vi } from 'vitest';
import { openOrderDetail } from '../../../../frontend/shell/bridges/order-detail';

afterEach(() => {
  document.body.innerHTML = '';
  vi.unstubAllGlobals();
});

/** 접는 칸을 다루는 Bootstrap. 편 칸의 id 를 적는다. */
function withBootstrap(): string[] {
  const opened: string[] = [];
  vi.stubGlobal('bootstrap', {
    Collapse: { getOrCreateInstance: (fold: Element) => ({ show: () => opened.push(fold.id) }) },
  });
  return opened;
}

it('목록에서는 그 주문의 접는 칸을 펴고, 남아 있는 다른 화면의 함수는 부르지 않는다', () => {
  const opened = withBootstrap();
  const leftover = vi.fn();
  vi.stubGlobal('loadOrderDetail', leftover);
  document.body.innerHTML = '<div id="order-detail-collapse-7"></div><div id="order-detail-collapse-8"></div>';

  openOrderDetail(8);

  expect(opened).toEqual(['order-detail-collapse-8']);
  expect(leftover).not.toHaveBeenCalled();
});

it('접는 칸이 없는 지도에서는 그 화면의 함수로 연다', () => {
  const load = vi.fn();
  vi.stubGlobal('loadOrderDetail', load);

  openOrderDetail(8);

  expect(load.mock.calls).toEqual([[8]]);
});

it('열 길이 아직 없으면 조용히 지나간다', () => {
  expect(() => openOrderDetail(8)).not.toThrow();

  document.body.innerHTML = '<div id="order-detail-collapse-8"></div>';
  expect(() => openOrderDetail(8)).not.toThrow();
});
