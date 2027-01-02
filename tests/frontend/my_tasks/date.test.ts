import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { MyTasks } from '../../../frontend/my_tasks/lib/types';
import { settled } from '../support/screen';
import { json, startServer } from '../support/server';
import { build, stepsAt } from './rows';

const SAVE = 'POST /api/orders/9102/construction-schedule';
const row = build(stepsAt('drawing'), { due: '', can_set: true });
const data = {
  today: '2026-12-24', counts: { todo: 0, late: 0, risky: 0 }, as_drawings: [], confirms: [], payments: [], holds: [], pay_inquiries: [], waiting: [],
  builds: [], unbuilt: [row], overdue: [], unpaid_after: [], schedule: [], undated: [], unplanned: [], unowned: [],
} satisfies MyTasks;

/** 창이 다 닫힌 뒤에 초점을 돌려주는 것까지 흉내 낸다. */
function stubModal(): void {
  const of = (element: Element) => ({
    show: () => element.dispatchEvent(new Event('shown.bs.modal')),
    hide: () => element.dispatchEvent(new Event('hidden.bs.modal')),
  });
  vi.stubGlobal('bootstrap', { Modal: { getOrCreateInstance: of, getInstance: of } });
}

/** 날짜 칸에서 1/11 을 고르고 [저장]을 누른다. */
async function save(answer: () => ReturnType<typeof json>) {
  const server = startServer();
  server.on('GET /api/my-tasks', () => json({ success: true, data, error: null }));
  server.on(SAVE, answer);
  const board = await import('../../../frontend/my_tasks/lib/board');
  await board.refreshBoard();
  const { askDay } = await import('../../../frontend/my_tasks/actions/date');
  document.body.innerHTML = '<input type="date" data-mytask-date data-mytask-id="9102" min="2026-12-24">';
  const input = document.querySelector('input')!;
  input.focus();
  input.value = '2027-01-11';
  askDay(input);
  document.querySelector<HTMLElement>('[data-mytask-submit]')!.click();
  await settled();
  return { server, input };
}

beforeEach(() => {
  vi.resetModules();
  stubModal();
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

it('시공일을 저장하면 날짜 칸을 떠나 목록이 곧바로 다시 그려지게 한다', async () => {
  const { server, input } = await save(() => json({ success: true, data: {} }));
  expect(server.sentTo(SAVE).map(({ body }) => body)).toEqual([{ date: '2027-01-11' }]);
  expect(document.querySelector('[data-mytask-dialog]')).toBeNull();
  expect(document.activeElement).not.toBe(input);
});

it('거절되면 창을 둔 채 까닭을 적는다', async () => {
  await save(() => json({ success: false, message: '권한이 없습니다.' }, 403));
  expect(document.querySelector('[data-mytask-error]')?.textContent).toBe('권한이 없습니다.');
});
