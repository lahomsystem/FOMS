/** 검색 칸에서 누르는 화살표와 Enter. */

import { expect, it } from 'vitest';
import { answer, openSearch, picked, press, recentTerms, type } from './search-screen';

it('아래 화살표는 마지막 결과에서, 위 화살표는 첫 결과에서 멈춘다', async () => {
  const { input, results } = await openSearch();
  type(input, '가나');
  answer(results);
  const seen = ['ArrowDown', 'ArrowDown', 'ArrowDown', 'ArrowDown', 'ArrowUp', 'ArrowUp', 'ArrowUp'].map((key) => {
    expect(press(input, key)).toBe(true);
    return picked(results);
  });
  expect(seen).toEqual([0, 1, 2, 2, 1, 0, 0]);
});

it('결과가 없으면 화살표를 막지 않는다', async () => {
  const { input } = await openSearch();
  type(input, '가나');
  expect(press(input, 'ArrowDown')).toBe(false);
});

it('화살표로 고른 결과를 Enter 로 연다', async () => {
  const { dialog, input, results, went } = await openSearch();
  type(input, '가나');
  answer(results);
  press(input, 'ArrowDown');
  press(input, 'ArrowDown');
  expect(press(input, 'Enter')).toBe(true);
  expect(went.mock.calls).toEqual([['/erp/orders/2']]);
  expect([dialog.open, results.innerHTML, recentTerms()]).toEqual([false, '', ['가나']]);
});

it('고른 것이 없으면 Enter 로 전체 결과 화면에 한 번만 간다', async () => {
  const { input, results, went } = await openSearch();
  type(input, ' 가나 ');
  answer(results);
  expect(press(input, 'Enter')).toBe(true);
  press(input, 'Enter');
  expect(went.mock.calls).toEqual([[`/erp/history/?q=${encodeURIComponent('가나')}&from_search=1`]]);
});

it.each([
  ['조합 중이라는 표시', { isComposing: true }],
  ['조합 중에 오는 키 번호', { keyCode: 229 }],
])('한글을 조합하는 중의 Enter 는 그냥 둔다: %s', async (_name, more) => {
  const { input, results, went } = await openSearch();
  type(input, '가나');
  answer(results);
  expect(press(input, 'Enter', more)).toBe(false);
  press(input, 'ArrowDown');
  expect(press(input, 'Enter', more)).toBe(false);
  expect(went).not.toHaveBeenCalled();
});

it('빈 칸에서는 Enter 가 아무 일도 하지 않는다', async () => {
  const { input, went } = await openSearch();
  type(input, '  ');
  expect(press(input, 'Enter')).toBe(false);
  expect(went).not.toHaveBeenCalled();
});

it('글을 새로 치거나 답이 새로 오면 고른 것이 풀린다', async () => {
  const { input, results, went } = await openSearch();
  type(input, '가나');
  answer(results);
  press(input, 'ArrowDown');
  answer(results);
  press(input, 'ArrowDown');
  expect(picked(results)).toBe(0);
  type(input, '가나다');
  press(input, 'Enter');
  expect(went.mock.calls[0]?.[0]).toContain('/erp/history/?q=');
});

it('다른 칸에서 누른 자판은 보지 않는다', async () => {
  const { input, results } = await openSearch();
  type(input, '가나');
  answer(results);
  expect(document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true, cancelable: true }))).toBe(true);
  expect(picked(results)).toBe(-1);
});

it('휴대폰 자판의 찾기 단추도 전체 결과 화면으로 간다', async () => {
  const { input, went } = await openSearch();
  type(input, '가나');
  input.dispatchEvent(new Event('search', { bubbles: true, cancelable: true }));
  expect(went).toHaveBeenCalledOnce();
});
