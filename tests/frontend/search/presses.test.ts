/** 검색 창에서 누르는 단추들과, 결과를 눌러 옮겨 가는 일. */

import { expect, it, vi } from 'vitest';
import { need, textsOf } from '../support/screen';
import { LISTENING, answer, keepRecent, openSearch, recentTerms, runScript, showScreen, type } from './search-screen';

const TAB = '.foms-search-overlay__tab';
const RESULT = '#foms-search-results [data-search-result]';

function tap(selector: string): boolean {
  return !need(document, selector).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
}

/** 가운데만 갈아 끼우는 셸. 부른 차례를 적어 둔다. */
function putShell(swaps: boolean, move: () => void = () => undefined): string[] {
  const calls: string[] = [];
  window.FOMS_ERP_SHELL = {
    isShellFragmentSwapUrl: (href) => { calls.push(`묻기 ${href}`); return swaps; },
    beginShellNavigationPending: () => { calls.push('기다림 표시'); },
    navigateByShell: (path, options) => { calls.push(`${path} ${JSON.stringify(options)}`); move(); },
  };
  return calls;
}

it('여는 단추를 누르면 비운 채 전체 묶음으로 연다', async () => {
  const { dialog, input, opener } = await openSearch();
  type(input, '가나');
  tap(`${TAB}[data-group="order"]`);
  expect(tap('[data-foms-search-close]')).toBe(true);
  expect(dialog.open).toBe(false);
  opener.click();
  expect([dialog.open, input.value, need<HTMLInputElement>(document, '#foms-search-group').value]).toEqual([true, '', 'all']);
  expect(textsOf(dialog, `${TAB}.is-active`)).toEqual(['전체']);
});

it('지우기는 글과 결과를 비우고 창은 그대로 둔다', async () => {
  const { dialog, input, results } = await openSearch();
  type(input, '가나');
  answer(results);
  expect(tap('[data-foms-search-clear]')).toBe(true);
  expect([dialog.open, input.value, results.innerHTML, document.activeElement]).toEqual([true, '', '', input]);
  expect(need(document, '#foms-search-results-wrap').hidden).toBe(true);
});

it('묶음을 고르면 고른 묶음을 적고 찾는 칸에 알린다. 글자가 그대로라 다시 찾지는 않는다(옛 결함)', async () => {
  const { dialog, input } = await openSearch();
  type(input, '가나');
  const searched = vi.fn();
  input.addEventListener('input', searched);
  tap(`${TAB}[data-group="drawing"]`);
  expect(need<HTMLInputElement>(document, '#foms-search-group').value).toBe('drawing');
  expect(textsOf(dialog, `${TAB}[aria-selected="true"]`)).toEqual(['도면']);
  expect(searched).toHaveBeenCalledOnce();
});

it('최근 검색어를 누르면 그 말의 전체 결과로 간다', async () => {
  keepRecent('나무', '가나');
  const { went } = await openSearch();
  tap('[data-foms-search-recent-term="가나"]');
  expect(went.mock.calls).toEqual([[`/erp/history/?q=${encodeURIComponent('가나')}&from_search=1`]]);
  expect(recentTerms()).toEqual(['가나', '나무']);
});

it('전체 결과 보기는 적힌 주소가 아니라 친 글로 간다', async () => {
  const { input, results, went } = await openSearch();
  type(input, '가나');
  answer(results);
  expect(tap('[data-search-history-fallback] span')).toBe(true);
  expect(went.mock.calls).toEqual([[`/erp/history/?q=${encodeURIComponent('가나')}&from_search=1`]]);
});

it('시공팀은 이력 화면으로 가지 않고 그 자리에서 다시 찾는다', async () => {
  const { dialog, input, results, went } = await openSearch('installer');
  type(input, '가나');
  answer(results);
  tap('[data-search-history-fallback]');
  expect(went).not.toHaveBeenCalled();
  expect([dialog.open, recentTerms()]).toEqual([true, ['가나']]);
});

it('창 밖에 있는 결과 줄은 건드리지 않는다', async () => {
  const { went } = await openSearch();
  expect(tap('#outside')).toBe(false);
  expect(went).not.toHaveBeenCalled();
});

it('셸이 갈아 끼울 수 있는 결과는 셸에 맡긴다', async () => {
  const { dialog, input, results, went } = await openSearch();
  const calls = putShell(true);
  type(input, '가나');
  answer(results);
  expect(tap(`${RESULT} span`)).toBe(true);
  expect(calls).toEqual([`묻기 ${window.location.origin}/erp/orders/1`, '기다림 표시', '/erp/orders/1 {"bypassCache":true}']);
  expect([went.mock.calls.length, dialog.open, recentTerms()]).toEqual([0, false, ['가나']]);
});

it.each([
  ['셸이 못 하는 주소', false, () => undefined],
  ['셸이 하다가 멈춤', true, () => { throw new Error('셸 오류'); }],
])('%s이면 화면을 통째로 옮긴다', async (_name, swaps, move) => {
  const { dialog, results, went } = await openSearch();
  putShell(swaps, move);
  answer(results);
  tap(RESULT);
  expect(went.mock.calls).toEqual([['/erp/orders/1']]);
  expect(dialog.open).toBe(false);
});

it('바깥 주소는 셸에 묻지 않는다', async () => {
  const { results, went } = await openSearch();
  const calls = putShell(true);
  answer(results);
  need(results, '[data-search-result]').setAttribute('href', 'https://example.test/a');
  tap(RESULT);
  expect([calls, went.mock.calls]).toEqual([[], [['https://example.test/a']]]);
});

it('갈 곳이 없는 결과는 창을 그대로 둔다', async () => {
  const { dialog, results, went } = await openSearch();
  answer(results);
  need(results, '[data-search-result]').setAttribute('href', '#');
  expect(tap(RESULT)).toBe(true);
  expect([went.mock.calls.length, dialog.open, results.innerHTML === '']).toEqual([0, true, false]);
});

it('첫 누름 스크립트가 손을 떼도록 옛 이름을 내놓는다', async () => {
  showScreen();
  await runScript();
  expect(Reflect.get(window, LISTENING)).toBe(true);
});

it('옛 스크립트가 이미 듣고 있으면 아무것도 걸지 않는다', async () => {
  const { dialog, opener } = showScreen();
  Reflect.set(window, LISTENING, true);
  await runScript();
  opener.click();
  expect(dialog.open).toBe(false);
});

it('스크립트가 돌기 전에 열어 둔 창은 친 글을 남기고 이어받는다', async () => {
  const { dialog, input } = showScreen();
  dialog.showModal();
  dialog.setAttribute('data-foms-early-open', '1');
  input.value = '가나';
  await runScript();
  expect([dialog.open, dialog.hasAttribute('data-foms-early-open'), input.value]).toEqual([true, false, '가나']);
});
