import { afterEach, describe, expect, it, vi } from 'vitest';

import { startLabelPrint } from '../../../frontend/order_detail/label-print';

afterEach(() => {
  document.body.innerHTML = '';
  vi.unstubAllGlobals();
  vi.resetModules();
});

/** 시험 환경의 창에는 인쇄 함수가 없어서 가짜를 달아 둔다. */
function stubPrint() {
  const print = vi.fn();
  vi.stubGlobal('print', print);
  window.print = print;
  return print;
}

function sheet(): HTMLButtonElement {
  document.body.innerHTML = '<button type="button" data-foms-label-print>인쇄</button>';
  return document.querySelector('button') as HTMLButtonElement;
}

describe('주문 라벨 인쇄 단추', () => {
  it('누르면 인쇄 창을 한 번 띄운다', () => {
    const print = stubPrint();
    const button = sheet();
    startLabelPrint();
    expect(print).not.toHaveBeenCalled();
    button.click();
    expect(print).toHaveBeenCalledTimes(1);
  });

  it('단추가 없는 화면에서는 아무 일도 없다', () => {
    expect(() => startLabelPrint()).not.toThrow();
  });

  it('라벨 장의 시작 파일이 단추를 살린다', async () => {
    const print = stubPrint();
    const button = sheet();
    await import('../../../frontend/order_detail/label-main');
    button.click();
    expect(print).toHaveBeenCalledTimes(1);
  });
});
