import { afterEach, expect, test, vi } from 'vitest';
import { startPhoneSheet } from '../../../../frontend/ship_board/phone/sheet';

afterEach(() => { vi.restoreAllMocks(); });

test('화면을 떠나면 문서에 건 듣기를 모두 뗀다', () => {
  const live: [string, unknown][] = [];
  const add = document.addEventListener.bind(document);
  const remove = document.removeEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((name: string, listener: EventListenerOrEventListenerObject, how?: unknown) => {
    live.push([name, listener]);
    add(name, listener, how as boolean);
  });
  vi.spyOn(document, 'removeEventListener').mockImplementation((name: string, listener: EventListenerOrEventListenerObject) => {
    live.splice(live.findIndex(([heard, by]) => heard === name && by === listener), 1);
    remove(name, listener);
  });
  document.body.innerHTML = '<div class="erp-dashboard-shipment"><div data-ship-ph></div></div>';
  const root = document.body.firstElementChild as HTMLElement;
  startPhoneSheet(root);
  expect(live.map(([name]) => name)).toContain('touchmove');
  root.remove();
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
  expect(live).toEqual([]);
});

test('끌기는 뒤 화면을 멈출 수 있게 듣는다', () => {
  const add = vi.spyOn(document, 'addEventListener');
  document.body.innerHTML = '<div class="erp-dashboard-shipment"></div>';
  startPhoneSheet(document.body.firstElementChild as HTMLElement);
  expect(add.mock.calls.find(([name]) => name === 'touchmove')?.[2]).toEqual({ passive: false });
});
