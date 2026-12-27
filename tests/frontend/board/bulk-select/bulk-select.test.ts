/** 태블릿에서 주문 줄을 길게 눌러 여럿 고르기. */

import { expect, onTestFinished, test, vi } from 'vitest';
import { need } from '../../support/screen';
import {
  BAR, SWAPS, announceSwap, barText, boxOf, chosen, hold, longPress, nameOf,
  open, openSheet, point, release, row, rowOf, runScript, tablet, tap,
} from './tablet-screen';

/** 옛 스크립트가 도는 탭에 남기는 이름. */
const OLD_SCRIPT = '__FOMS_TABLET_BULK_SELECT_BOUND';

test('0.5초를 누르고 있어야 고르고, 손을 떼도 옆 창이 열리지 않는다', async () => {
  await open();
  hold(nameOf(1), 499);
  expect([chosen(), barText()]).toEqual([[], null]);

  vi.advanceTimersByTime(1);
  expect([chosen(), barText()]).toEqual([[1], '1건 선택됨']);

  release(nameOf(1));
  expect([chosen(), barText()]).toEqual([[1], '1건 선택됨']);
  expect(openSheet).not.toHaveBeenCalled();
});

test('고르는 동안 줄을 누르면 더 고르거나 빼고, 다 빼면 바가 사라진 뒤 옆 창이 다시 열린다', async () => {
  await open();
  longPress(nameOf(1));
  tap(nameOf(3));
  expect([chosen(), barText()]).toEqual([[1, 3], '2건 선택됨']);

  tap(nameOf(1));
  tap(nameOf(3));
  expect([chosen(), barText()]).toEqual([[], null]);
  expect(openSheet).not.toHaveBeenCalled();

  tap(nameOf(1));
  expect(chosen()).toEqual([]);
  expect(openSheet).toHaveBeenCalledOnce();
});

test('이미 고른 줄을 길게 눌러도 빠지지 않는다', async () => {
  await open();
  longPress(nameOf(1));
  const changed = vi.fn();
  need(document, '#erp-grid').addEventListener('change', changed);
  longPress(nameOf(1));

  expect([chosen(), barText()]).toEqual([[1], '1건 선택됨']);
  expect(changed).not.toHaveBeenCalled();
});

test.each([
  ['가로로 10px', { clientX: 110 }, [1]],
  ['가로로 11px', { clientX: 111 }, []],
  ['세로로 10px', { clientY: 90 }, [1]],
  ['세로로 11px', { clientY: 89 }, []],
])('누른 채 %s 움직이면 고른 줄은 정해진 대로다', async (_name, moved, expected) => {
  await open();
  hold(nameOf(1), 200);
  point(nameOf(1), 'pointermove', moved);
  vi.advanceTimersByTime(300);

  expect(chosen()).toEqual(expected);
});

test.each(['pointerup', 'pointercancel'])('시간이 되기 전에 %s 이 오면 고르지 않는다', async (type) => {
  await open();
  hold(nameOf(1), 499);
  point(nameOf(1), type);
  vi.advanceTimersByTime(500);

  expect(chosen()).toEqual([]);
});

test('다른 줄을 다시 누르면 앞서 누르던 줄은 잊는다', async () => {
  await open();
  hold(nameOf(1), 300);
  hold(nameOf(2), 500);

  expect(chosen()).toEqual([2]);
});

test('마우스는 왼쪽 단추로 눌러야 고른다', async () => {
  await open();
  hold(nameOf(1), 500, { pointerType: 'mouse', button: 2 });
  expect(chosen()).toEqual([]);

  hold(nameOf(1), 500, { pointerType: 'mouse', button: 0 });
  expect(chosen()).toEqual([1]);
});

test('줄 안의 단추와 체크박스는 고르는 동안에도 제 할 일을 한다', async () => {
  await open();
  const button = need(row(2), 'button');
  const pressed = vi.fn();
  button.addEventListener('click', pressed);
  longPress(button);
  expect(chosen()).toEqual([]);

  longPress(nameOf(1));
  tap(button);
  expect(pressed).toHaveBeenCalledTimes(2);
  expect(chosen()).toEqual([1]);

  tap(boxOf(2));
  expect([chosen(), barText()]).toEqual([[1, 2], '2건 선택됨']);
});

test('체크박스가 없는 줄은 길게 눌러도 고르지 않고, 고르는 동안 눌러도 옆 창이 열리지 않는다', async () => {
  await open(rowOf(1) + rowOf(2, ''));
  longPress(nameOf(2));
  expect(barText()).toBeNull();
  expect(openSheet).toHaveBeenCalledOnce();

  longPress(nameOf(1));
  tap(nameOf(2));
  expect(chosen()).toEqual([1]);
  expect(openSheet).toHaveBeenCalledOnce();
});

test('길게 누른 뒤 클릭이 따라오지 않아도 다음에 누른 줄은 제대로 고른다', async () => {
  await open();
  hold(nameOf(1));
  point(nameOf(1), 'pointercancel');
  tap(nameOf(2));

  expect(chosen()).toEqual([1, 2]);
});

test('전체 선택을 바꾸면 고른 수를 다시 센다', async () => {
  await open();
  for (const id of [1, 2, 3]) boxOf(id).checked = true;
  need(document, '#erp-grid-select-all').dispatchEvent(new Event('change', { bubbles: true }));

  expect([chosen(), barText()]).toEqual([[1, 2, 3], '3건 선택됨']);
});

test('바의 "상태 일괄 변경"은 표 위의 상태 칸으로 옮겨 간다', async () => {
  await open();
  const select = need(document, '#erp-grid-bulk-status');
  const scrolled = vi.fn();
  select.scrollIntoView = scrolled;
  longPress(nameOf(1));
  tap(need(document, '.foms-tablet-bulk-bar__action'));

  expect(document.activeElement).toBe(select);
  expect(scrolled).toHaveBeenCalledWith({ block: 'nearest' });
  expect([chosen(), barText()]).toEqual([[1], '1건 선택됨']);
});

test('바의 "선택 해제"는 고른 것을 모두 빼고, 뺀 체크박스마다 바뀌었다고 알린다', async () => {
  await open();
  longPress(nameOf(1));
  tap(nameOf(3));
  const selectAll = need<HTMLInputElement>(document, '#erp-grid-select-all');
  selectAll.checked = true;
  const changed: unknown[] = [];
  need(document, '#erp-grid').addEventListener('change', ({ target }) => changed.push(target));
  tap(need(document, '.foms-tablet-bulk-bar__clear'));

  expect([chosen(), barText()]).toEqual([[], null]);
  expect(selectAll.checked).toBe(false);
  expect(changed).toEqual([boxOf(1), boxOf(3)]);
});

test('PC 나 세로 화면에서는 길게 눌러도 고르지 않고 옆 창을 막지 않는다', async () => {
  await open();
  tablet.matches = false;
  longPress(nameOf(1));

  expect(chosen()).toEqual([]);
  expect(openSheet).toHaveBeenCalledOnce();
});

test('태블릿 스타일이 실리기 전에는 길게 눌러도 고르지 않는다', async () => {
  document.body.style.removeProperty('--foms-tablet-ui');
  await open();
  longPress(nameOf(1));
  expect(chosen()).toEqual([]);

  document.body.style.setProperty('--foms-tablet-ui', 'ready');
  longPress(nameOf(1));
  expect(chosen()).toEqual([1]);
});

test('세로로 돌리면 바를 감추고, 체크해 둔 것은 그대로 둔다', async () => {
  await open();
  longPress(nameOf(1));
  tablet.turn(true);
  expect(barText()).toBe('1건 선택됨');

  tablet.turn(false);
  expect([chosen(), barText()]).toEqual([[1], null]);
});

test.each(SWAPS)('%s: 표가 새로 그려지면 바를 감추고 누르던 것을 잊는다', async (name) => {
  await open();
  longPress(nameOf(1));
  row(1).remove();
  hold(nameOf(2), 300);
  announceSwap([name]);
  vi.advanceTimersByTime(500);

  expect([chosen(), barText()]).toEqual([[], null]);
});

test('다른 화면으로 가면 바를 치우고, 돌아오면 바 하나로 다시 고른다', async () => {
  await open();
  longPress(nameOf(1));
  document.body.querySelector('.erp-dashboard-orders')?.remove();
  announceSwap();
  expect([document.querySelector(BAR), barText()]).toEqual([null, null]);

  await open();
  await runScript();
  longPress(nameOf(2));
  tap(nameOf(3));
  expect([chosen(), barText()]).toEqual([[2, 3], '2건 선택됨']);
  expect(document.querySelectorAll(BAR)).toHaveLength(1);
});

test('옛 스크립트가 늦게 실려도 그쪽에 맡기고 물러난다', async () => {
  await open();
  Object.assign(window, { [OLD_SCRIPT]: true });
  onTestFinished(() => { Reflect.deleteProperty(window, OLD_SCRIPT); });
  longPress(nameOf(1));
  boxOf(2).click();

  expect(boxOf(1).checked).toBe(false);
  expect(document.querySelector(BAR)).toBeNull();
});
