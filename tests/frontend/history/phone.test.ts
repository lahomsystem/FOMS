/** 휴대폰의 과거 이력 화면. 커서를 두는 일과 주소에 적힌 주문을 눈에 띄게 보이는 일. */

import { beforeEach, expect, it, onTestFinished, vi } from 'vitest';
import { need } from '../support/screen';
import { EMPTY, card, leaveAfter, runScript, showScreen, tellSwapped } from './history-screen';

const SEARCH = 'erp-history-search-q';

/** 화면이 휴대폰 너비인지 정한다. */
function setPhone(narrow: boolean): void {
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: narrow && query === '(max-width: 991.98px)' }));
}

function setAddress(query: string): void {
  window.history.replaceState(null, '', `/erp/history/${query}`);
}

beforeEach(() => {
  leaveAfter();
  setPhone(true);
  setAddress('');
  onTestFinished(() => { vi.unstubAllGlobals(); setAddress(''); });
});

it('아직 찾지 않은 화면이면 찾는 칸에 커서를 둔다', async () => {
  showScreen([], EMPTY);
  await runScript();
  expect(document.activeElement?.id).toBe(SEARCH);
});

it.each([
  ['PC 너비', false, EMPTY, true],
  ['찾은 주문이 있는 화면', true, card(31), true],
  ['옛 휴대폰 화면', true, EMPTY, false],
])('%s에서는 커서를 옮기지 않는다', async (_name, narrow, phone, v2) => {
  setPhone(narrow);
  showScreen([], phone, v2);
  await runScript();
  expect(document.activeElement?.id).not.toBe(SEARCH);
});

it('주소에 적힌 주문의 카드만 눈에 띄게 하고 그 자리로 옮긴다', async () => {
  vi.useFakeTimers();
  onTestFinished(() => { vi.useRealTimers(); });
  setAddress('?focus_order=32');
  const root = showScreen([], card(31) + card(32));
  const target = need(root, '[data-order-id="32"]');
  target.scrollIntoView = vi.fn();

  await runScript();
  vi.advanceTimersByTime(120);

  expect(Array.from(root.querySelectorAll('.is-focused'))).toEqual([target]);
  expect(target.scrollIntoView).toHaveBeenCalledWith({ behavior: 'smooth', block: 'center' });
});

it('화면을 갈아 끼우면 새 화면에서 한 번만 다시 한다', async () => {
  showScreen([], EMPTY);
  await runScript();
  showScreen([], EMPTY);
  const focus = vi.spyOn(need(document, `#${SEARCH}`), 'focus');

  tellSwapped();
  await runScript();

  expect(focus.mock.calls).toEqual([[{ preventScroll: true }]]);
});

it('보이는 동안 옆 창이 열려 신호가 오면 다시 하고, 화면을 떠나면 걸어 둔 신호를 모두 뗀다', async () => {
  const added = vi.spyOn(document, 'addEventListener');
  const removed = vi.spyOn(document, 'removeEventListener');
  onTestFinished(() => { vi.restoreAllMocks(); });
  showScreen([], EMPTY);
  await runScript();
  const focus = vi.spyOn(need(document, `#${SEARCH}`), 'focus');

  tellSwapped();
  expect(focus).toHaveBeenCalledTimes(1);
  expect(removed).not.toHaveBeenCalled();

  document.body.innerHTML = '';
  tellSwapped();
  expect(removed.mock.calls).toEqual(expect.arrayContaining(added.mock.calls));
});
