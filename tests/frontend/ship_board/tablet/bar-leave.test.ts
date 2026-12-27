import { afterEach, expect, test, vi } from 'vitest';
import { startDateBar } from '../../../../frontend/ship_board/tablet/date-bar';
import { startPartnerDrop } from '../../../../frontend/ship_board/tablet/partner-drop';
import { startRowDrawer } from '../../../../frontend/ship_board/tablet/row-drawer';
import { startSpareStrip } from '../../../../frontend/ship_board/tablet/spare-strip';
import { comeBack, goElsewhere } from '../leaving';
import { screenWith } from './bar-scenes';

afterEach(() => { vi.restoreAllMocks(); });

test.each([
  ['여유 띠', startSpareStrip, true], ['협력사 서랍', startPartnerDrop, true], ['줄 서랍', startRowDrawer, true],
  // 시공 화면이 같은 날짜 띠를 옛 스크립트로 움직이므로 떠나는 즉시 뗀다.
  ['날짜 띠', startDateBar, false],
])('%s: 새 출고 화면이 오면 듣던 것을 모두 뗀다', (_, start, staysElsewhere) => {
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
  goElsewhere(root);
  expect(live.length > 0).toBe(staysElsewhere);
  comeBack();
  expect(live).toEqual([]);
});
