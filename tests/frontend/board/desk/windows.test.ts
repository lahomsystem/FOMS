/** 창의 단추를 누르면 옛 도면 스크립트의 함수가 불리는지. */
import { afterEach, expect, test, vi } from 'vitest';
import { bindWindows } from '../../../../frontend/board/desk/windows';

afterEach(() => {
  Reflect.deleteProperty(window, 'saveDraftsmanAssignment');
  Reflect.deleteProperty(window, 'submitDrawingRevision');
  document.body.innerHTML = '';
});

test('단추마다 제 함수를 한 번씩 부르고, 늦게 실린 함수도 찾는다', () => {
  document.body.innerHTML = '<button data-board-save-draftsmen></button><button data-board-send-revision></button>';
  bindWindows(document.body);
  const [save, send] = Array.from(document.querySelectorAll('button'));
  send!.click(); // 옛 스크립트가 아직 없으면 아무 일도 없다.
  const jobs = { saveDraftsmanAssignment: vi.fn(), submitDrawingRevision: vi.fn() };
  Object.assign(window, jobs);
  send!.click();
  expect([jobs.saveDraftsmanAssignment.mock.calls.length, jobs.submitDrawingRevision.mock.calls.length]).toEqual([0, 1]);
  save!.click();
  expect([jobs.saveDraftsmanAssignment.mock.calls.length, jobs.submitDrawingRevision.mock.calls.length]).toEqual([1, 1]);
});
