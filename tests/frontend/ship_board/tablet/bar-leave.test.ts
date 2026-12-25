import { afterEach, expect, test, vi } from 'vitest';
import { startDateBar } from '../../../../frontend/ship_board/tablet/date-bar';
import { startPartnerDrop } from '../../../../frontend/ship_board/tablet/partner-drop';
import { startRowDrawer } from '../../../../frontend/ship_board/tablet/row-drawer';
import { startSpareStrip } from '../../../../frontend/ship_board/tablet/spare-strip';
import { screenWith, tellSwapped } from './bar-scenes';

afterEach(() => { vi.restoreAllMocks(); });

test.each([
  ['여유 띠', startSpareStrip], ['날짜 띠', startDateBar], ['협력사 서랍', startPartnerDrop], ['줄 서랍', startRowDrawer],
])('%s: 화면을 떠나면 듣던 것을 모두 뗀다', (_, start) => {
  const live: [string, unknown, boolean][] = [];
  for (const target of [document, window as unknown as Document]) {
    const add = target.addEventListener.bind(target);
    const remove = target.removeEventListener.bind(target);
    vi.spyOn(target, 'addEventListener').mockImplementation((name: string, listener: EventListenerOrEventListenerObject, how?: unknown) => {
      live.push([name, listener, how === true]);
      add(name, listener, how as boolean);
    });
    vi.spyOn(target, 'removeEventListener').mockImplementation((name: string, listener: EventListenerOrEventListenerObject, how?: unknown) => {
      const at = live.findIndex(([heard, by, early]) => heard === name && by === listener && early === (how === true));
      if (at >= 0) live.splice(at, 1);
      remove(name, listener, how as boolean);
    });
  }
  document.body.innerHTML = `<div class="erp-dashboard-shipment">${screenWith()}</div>`;
  const root = document.body.firstElementChild as HTMLElement;
  start(root);
  expect(live.length).toBeGreaterThan(1);
  root.remove();
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
  tellSwapped();
  expect(live).toEqual([]);
});
