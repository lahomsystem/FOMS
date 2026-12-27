import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { Confirm, MyTasks } from '../../../frontend/my_tasks/lib/types';
import { settled } from '../support/screen';
import { json, startServer } from '../support/server';
import { build, drawn, stepsAt, words } from './rows';

const TODAY = '2026-12-24';
const LATE = { by: '2026-12-22', late: 2, note: '공장에서 만드는 중입니다.' };

const tasks = (more: Partial<MyTasks>): MyTasks => ({
  today: TODAY, counts: { todo: 0, late: 0, risky: 0 }, as_drawings: [], confirms: [], payments: [], waiting: [],
  builds: [], unbuilt: [], overdue: [], unpaid_after: [], schedule: [], undated: [], unplanned: [], unowned: [], ...more,
});

const waiting: Confirm = {
  id: 9102, name: '김가상', phone: '', round: '2차', state: 'sent', since: '', days: 6, just_now: false, late: true, sub: '12/18 10:00 알림톡',
  due: '2026-12-28', files: [], can: ['send', 'revise', 'confirm'],
};

/** 받은 목록이 화면에 하나뿐이라 시험마다 새로 불러와 채운다. */
async function show(data: MyTasks, openKey = '') {
  startServer().on('GET /api/my-tasks', () => json({ success: true, data, error: null }));
  const board = await import('../../../frontend/my_tasks/lib/board');
  void board.refreshBoard();
  await settled();
  const { toggleRow } = await import('../../../frontend/my_tasks/lib/open-row');
  if (openKey) toggleRow(openKey);
  const phone = await import('../../../frontend/my_tasks/phone/schedule');
  const desk = await import('../../../frontend/my_tasks/desk/schedule');
  return { phone: drawn(phone.scheduleList(data, new Set())), desk: drawn(desk.scheduleBody(data, new Set())) };
}

const acts = (box: Element) => [...box.querySelectorAll<HTMLElement>('[data-mytask-act]')].map((button) => button.dataset.mytaskAct);
const chips = (box: Element) => [...box.querySelectorAll('.mytask-chip')].map(words);

beforeEach(() => {
  vi.resetModules();
  window.sessionStorage.clear();
});
afterEach(() => { vi.restoreAllMocks(); });

it('단계마다 끝난 날과 끝나야 하는 날을 적고, 늦은 단계만 며칠 늦었는지 적는다', async () => {
  const { track } = await import('../../../frontend/my_tasks/lib/track');
  const steps = stepsAt('confirm', { by: '2026-12-22', late: 2 });
  Object.assign(steps[0]!, { day: '2026-12-10' });
  Object.assign(steps[3]!, { by: '2026-12-26' });
  Object.assign(steps[4]!, { day: '2026-12-28' });
  const cells = [...drawn(track(build(steps), TODAY)).querySelectorAll('.mytask-step')];
  expect(cells.map((cell) => words(cell.querySelector('small')!))).toEqual(['12/10', '끝남', '2일 늦음', '12/26까지', '12/28']);
  expect(cells.map((cell) => cell.className.split('is-')[1])).toEqual(['done', 'done', 'late', 'todo', 'todo']);
});

it('앞 단계가 밀려 이미 지난 날은 적지 않고, 오늘까지인 날은 적는다', async () => {
  const { track } = await import('../../../frontend/my_tasks/lib/track');
  const steps = stepsAt('drawing', { by: '2026-12-22', late: 2 });
  Object.assign(steps[2]!, { by: '2026-12-23' });
  Object.assign(steps[3]!, { by: TODAY });
  const small = [...drawn(track(build(steps), TODAY)).querySelectorAll('small')].map(words);
  expect(small.slice(1, 4)).toEqual(['2일 늦음', '', '12/24까지']);
});

it('보낸 때와 못 보낸 까닭만 한 줄 더 적고, 안 보냈다는 말은 되풀이하지 않는다', async () => {
  const row = build(stepsAt('confirm', { note: '고객에게 아직 안 보냈습니다.' }));
  const seen = async (state: Confirm['state'], sub: string) => {
    const { phone, desk } = await show(tasks({ builds: [row], confirms: [{ ...waiting, state, sub }] }));
    return [phone, desk].map((box) => words(box).includes(sub));
  };
  await show(tasks({ builds: [row] }), 'build:9102');
  expect(await seen('sent', '12/18 10:00 알림톡')).toEqual([true, true]);
  expect(await seen('failed', '번호가 틀렸습니다.')).toEqual([true, true]);
  for (const state of ['unsent', 'append', 'unsure'] as const) expect(await seen(state, '되풀이하는 말')).toEqual([false, false]);
});

it('시공일이 없으면 할 날 대신 하는 중과 미정으로 적는다', async () => {
  const { track } = await import('../../../frontend/my_tasks/lib/track');
  const small = (now: 'measure' | 'drawing') => [...drawn(track(build(stepsAt(now), { due: '' }), TODAY)).querySelectorAll('small')].map(words);
  expect(small('drawing')).toEqual(['끝남', '하는 중', '', '', '미정']);
  expect(small('measure')).toEqual(['미정', '', '', '', '미정']);
});

it('늦으면 빨간 딱지, 오늘까지면 노란 딱지이고 여유가 있으면 딱지가 없다', async () => {
  const { paceTag } = await import('../../../frontend/my_tasks/lib/track');
  expect(paceTag(build(stepsAt('production', LATE)), TODAY)).toEqual(['risk', '생산 2일 늦음']);
  expect(paceTag(build(stepsAt('confirm', { by: TODAY })), TODAY)).toEqual(['warn', '고객컨펌 오늘까지']);
  expect(paceTag(build(stepsAt('drawing', { by: '2026-12-28' })), TODAY)).toBeUndefined();
  expect(paceTag(build(stepsAt('')), TODAY)).toBeUndefined();
});

it('휴대폰은 펼친 줄에만, PC 는 늘 고객 컨펌 단추를 보인다', async () => {
  const row = build(stepsAt('confirm', { by: '2026-12-23', late: 1, note: '고객에게 보낸 지 6일 됐습니다.' }));
  const data = tasks({ builds: [row], confirms: [waiting], counts: { todo: 1, late: 1, risky: 1 } });
  const closed = await show(data);
  expect([acts(closed.phone), acts(closed.desk)]).toEqual([[], ['resend', 'revise', 'confirm']]);
  expect(words(closed.phone)).toContain('늦음 1건');
  const { phone } = await show(data, 'build:9102');
  expect(acts(phone)).toEqual(['resend', 'revise', 'confirm']);
  expect(words(phone)).toContain('고객에게 보낸 지 6일 됐습니다.12/23(수)까지 끝났어야 합니다. 1일 늦었습니다.');
});

it('실측 완료 단추는 누를 수 있는 주문에만 나온다', async () => {
  const row = build(stepsAt('measure'), { can_measure: true });
  expect(acts((await show(tasks({ builds: [row] }))).desk)).toEqual(['measured']);
  expect(acts((await show(tasks({ builds: [row] }), 'build:9102')).phone)).toEqual(['measured']);
  expect(acts((await show(tasks({ builds: [{ ...row, can_measure: false }] }))).desk)).toEqual([]);
});

it('시공일이 없는 주문에는 날짜 칸이 있고, 못 넣는 사람에게는 없다', async () => {
  const row = build(stepsAt('drawing'), { due: '', soon: false, can_set: true });
  const { phone, desk } = await show(tasks({ unbuilt: [row] }));
  expect([phone, desk].map((box) => box.querySelectorAll('[data-mytask-date]').length)).toEqual([1, 1]);
  const looks = await show(tasks({ unbuilt: [{ ...row, can_set: false }] }));
  expect([looks.phone, looks.desk].map((box) => box.querySelectorAll('[data-mytask-date]').length)).toEqual([0, 0]);
});

it('잔금과, 다른 제품이 또 시공하러 가는 날을 적는다', async () => {
  const row = build(stepsAt('production', LATE), { balance: '48만', also: ['2026-12-30', '2027-01-04'] });
  const { phone, desk } = await show(tasks({ builds: [row] }), 'build:9102');
  expect(chips(phone)).toEqual(['생산 2일 늦음', '잔금 48만']);
  expect(chips(desk)).toEqual(['생산 2일 늦음', '잔금 48만']);
  for (const box of [phone, desk]) expect(words(box)).toContain('12/30(수) · 1/4(월)에도 시공합니다.');
});

it('아무 일정도 없으면 없다고 적는다', async () => {
  const { phone, desk } = await show(tasks({}));
  expect([phone, desk].map(words)).toEqual(['잡힌 일정이 없습니다.', '잡힌 일정이 없습니다.']);
});
