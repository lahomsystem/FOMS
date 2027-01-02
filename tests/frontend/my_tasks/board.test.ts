import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { MyTasks } from '../../../frontend/my_tasks/lib/types';
import { settled } from '../support/screen';
import { cut, delayed, json, page, startServer } from '../support/server';

const LIST = 'GET /api/my-tasks';
const MINUTE = 60_000;

const tasks = (todo: number): MyTasks => ({
  today: '2026-12-24', counts: { todo, late: 0, risky: 0 }, as_drawings: [], confirms: [], payments: [], holds: [], pay_inquiries: [], waiting: [],
  builds: [], unbuilt: [], overdue: [], unpaid_after: [], schedule: [], undated: [], unplanned: [], unowned: [],
});
const answer = (todo: number) => json({ success: true, data: tasks(todo), error: null });

/** 목록은 화면에 하나뿐이라 시험마다 새로 불러온다. */
const load = () => import('../../../frontend/my_tasks/lib/board');

beforeEach(() => {
  vi.resetModules();
  window.sessionStorage.clear();
  vi.spyOn(console, 'warn').mockImplementation(() => undefined);
});
afterEach(() => { vi.restoreAllMocks(); });

it('창을 열 때마다 새로 받되, 받는 중이면 겹쳐 받지 않는다', async () => {
  const server = startServer();
  const slow = delayed();
  server.on(LIST, () => slow.reply);
  const board = await load();
  board.openBoard('7');
  board.refreshOnOpen();
  expect(server.sentTo(LIST)).toHaveLength(1);

  slow.send(answer(3));
  await settled();
  server.on(LIST, () => answer(2));
  board.refreshOnOpen();
  await settled();
  expect(server.sentTo(LIST)).toHaveLength(2);
  expect(board.currentBoard().counts?.todo).toBe(2);
});

it.each([['서버 오류', () => page(500)], ['끊김', () => cut]])('다시 받다가 실패하면(%s) 앞서 받은 목록과 숫자가 남는다', async (_, reply) => {
  const server = startServer();
  server.on(LIST, () => answer(3));
  const board = await load();
  board.openBoard('7');
  await settled();

  server.on(LIST, reply);
  await board.refreshBoard();
  expect(board.currentBoard()).toMatchObject({ status: 'failed', data: { counts: { todo: 3 } }, counts: { todo: 3 } });
});

it('처음부터 못 받으면 숫자를 모른다고 한다', async () => {
  startServer().on(LIST, () => page(500));
  const board = await load();
  board.openBoard('7');
  await settled();
  expect(board.currentBoard()).toEqual({ status: 'failed', data: null, counts: null });
});

it('겹쳐 받으면 마지막에 부른 것만 쓴다', async () => {
  const server = startServer();
  const [first, second] = [delayed(), delayed()];
  const replies = [first.reply, second.reply];
  server.on(LIST, () => replies.shift() ?? answer(0));
  const board = await load();
  const done = [board.refreshBoard(), board.refreshBoard()];
  second.send(answer(5));
  await settled();
  first.send(answer(9));
  await Promise.all(done);
  expect(board.currentBoard().counts?.todo).toBe(5);
});

it('다른 화면에서 1분 안에 받은 숫자는 받지 않고 보이고, 다른 사람의 숫자는 쓰지 않는다', async () => {
  const server = startServer();
  server.on(LIST, () => answer(3));
  (await load()).openBoard('7');
  await settled();

  vi.resetModules();
  const next = await load();
  next.openBoard('7');
  expect(next.currentBoard()).toMatchObject({ data: null, counts: { todo: 3 } });
  expect(server.sentTo(LIST)).toHaveLength(1);

  vi.resetModules();
  const other = await load();
  other.openBoard('8');
  expect(other.currentBoard().counts).toBeNull();
  await settled();
  expect(server.sentTo(LIST)).toHaveLength(2);
});

it('탭으로 돌아왔을 때는 받은 지 1분이 지났을 때만 다시 받는다', async () => {
  const server = startServer();
  server.on(LIST, () => answer(3));
  const board = await load();
  board.openBoard('7');
  await settled();
  board.refreshIfStale();
  expect(server.sentTo(LIST)).toHaveLength(1);

  const now = Date.now();
  vi.spyOn(Date, 'now').mockReturnValue(now + MINUTE + 1000);
  board.refreshIfStale();
  await settled();
  expect(server.sentTo(LIST)).toHaveLength(2);
});

it('날짜를 고르는 동안에는 알리지 않고, 칸을 떠난 뒤에 알린다', async () => {
  startServer().on(LIST, () => answer(3));
  const board = await load();
  const listener = vi.fn();
  board.watchBoard(listener);
  document.body.innerHTML = '<input type="date" data-mytask-date>';
  const input = document.querySelector('input');
  input?.focus();
  await board.refreshBoard();
  expect(listener).not.toHaveBeenCalled();

  input?.blur();
  board.tellMissed();
  board.tellMissed();
  expect(listener).toHaveBeenCalledTimes(1);
});
