import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { Build, Confirm, MyTasks, Step } from '../../../frontend/my_tasks/lib/types';
import { settled } from '../support/screen';
import { json, startServer } from '../support/server';
import { build, drawn, stepsAt, words } from './rows';

const TODAY = '2026-12-24';
const LATE = { by: '2026-12-22', late: 2, note: '공장에서 만드는 중입니다.' };

const tasks = (more: Partial<MyTasks>): MyTasks => ({
  today: TODAY, counts: { todo: 0, late: 0, risky: 0 }, as_drawings: [], confirms: [], payments: [], holds: [], pay_inquiries: [], waiting: [],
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
  const { closeRow, toggleRow } = await import('../../../frontend/my_tasks/lib/open-row');
  closeRow();
  if (openKey) toggleRow(openKey);
  const phone = await import('../../../frontend/my_tasks/phone/schedule');
  const opened = new Set([openKey]);
  const desk = await import('../../../frontend/my_tasks/desk/schedule');
  return { phone: drawn(phone.scheduleList(data, new Set())), desk: drawn(desk.scheduleBody(data, opened)) };
}

const acts = (box: Element) => [...box.querySelectorAll<HTMLElement>('[data-mytask-act]')].map((button) => button.dataset.mytaskAct);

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
    const { phone, desk } = await show(tasks({ builds: [row], confirms: [{ ...waiting, state, sub }] }), 'build:9102');
    return [phone, desk].map((box) => words(box).includes(sub));
  };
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

it('줄에는 단계마다 칸 하나를 두고, 지금 단계에만 늦은 날수나 끝나야 하는 날을 적는다', async () => {
  const cells = async (steps: Step[]) => {
    const { phone, desk } = await show(tasks({ builds: [build(steps)] }));
    const [first, second] = [phone, desk].map((box) => [...box.querySelectorAll('.mytask-cell')].map((cell) => [cell.className.split(' ')[1], words(cell)]));
    expect(second).toEqual(first);
    return first;
  };
  const [done, todo] = [['is-done', '✓'], ['is-todo', '']];
  expect(await cells(stepsAt('confirm', { by: '2026-12-22', late: 2 }))).toEqual([done, done, ['is-late', '2일늦음'], todo]);
  expect(await cells(stepsAt('production', { by: TODAY }))).toEqual([done, done, done, ['is-today', '오늘까지']]);
  expect(await cells(stepsAt('drawing', { by: '2026-12-28' }))).toEqual([done, ['is-now', '12/28까지'], todo, todo]);
  expect(await cells(stepsAt('drawing'))).toEqual([done, ['is-now', '하는 중'], todo, todo]);
  expect(await cells(stepsAt('measure', { day: '2026-12-26' }))).toEqual([['is-now', '12/26'], todo, todo, todo]);
  expect(await cells(stepsAt('measure'))).toEqual([['is-now', '미정'], todo, todo, todo]);
  expect(await cells(stepsAt('build'))).toEqual([done, done, done, done]);
});

it('화면을 읽어 주는 말에는 단계 이름이 들어간다', async () => {
  const { phone } = await show(tasks({ builds: [build(stepsAt('confirm', { by: '2026-12-22', late: 2 }))] }));
  const spoken = [...phone.querySelectorAll('.mytask-cell')].map((cell) => cell.getAttribute('aria-label'));
  expect(spoken).toEqual(['실측 끝남', '도면 끝남', '고객컨펌 2일 늦음', '생산 아직']);
});

it('휴대폰도 PC 도 줄을 펼쳐야 단계별 날짜와 고객 컨펌 단추가 나온다', async () => {
  const row = build(stepsAt('confirm', { by: '2026-12-23', late: 1, note: '고객에게 보낸 지 6일 됐습니다.' }));
  const data = tasks({ builds: [row], confirms: [waiting], counts: { todo: 1, late: 1, risky: 1 } });
  const closed = await show(data);
  expect(words(closed.phone)).toContain('늦음 1건');
  for (const box of [closed.phone, closed.desk]) expect([acts(box), box.querySelector('.mytask-track')]).toEqual([[], null]);
  const opened = await show(data, 'build:9102');
  for (const box of [opened.phone, opened.desk]) {
    expect(acts(box)).toEqual(['resend', 'revise', 'confirm']);
    expect(box.querySelectorAll('.mytask-step')).toHaveLength(5);
    expect(words(box)).toContain('서울시 가상구 #9102');
    expect(words(box)).toContain('고객에게 보낸 지 6일 됐습니다.12/23(수)까지 끝났어야 합니다. 1일 늦었습니다.');
  }
});

it('실측 완료 단추는 누를 수 있는 주문에만 나온다', async () => {
  const row = build(stepsAt('measure'), { can_measure: true });
  const seen = async (one: Build) => Object.values(await show(tasks({ builds: [one] }), 'build:9102')).map(acts);
  expect(await seen(row)).toEqual([['measured'], ['measured']]);
  expect(await seen({ ...row, can_measure: false })).toEqual([[], []]);
});

it('시공일이 없는 주문을 펼치면 날짜 칸이 있고, 못 넣는 사람에게는 없다', async () => {
  const row = build(stepsAt('drawing'), { due: '', soon: false, can_set: true });
  const inputs = async (one: Build, key: string) => Object.values(await show(tasks({ unbuilt: [one] }), key))
    .map((box) => box.querySelectorAll('[data-mytask-date]').length);
  expect(words((await show(tasks({ unbuilt: [row] }))).phone)).toContain('미정김가상');
  expect(await inputs(row, '')).toEqual([0, 0]);
  expect(await inputs(row, 'build:9102')).toEqual([1, 1]);
  expect(await inputs({ ...row, can_set: false }, 'build:9102')).toEqual([0, 0]);
});

it('잔금이 있으면 제품 자리에 적고, 펼치면 다른 제품이 또 시공하러 가는 날도 적는다', async () => {
  const row = build(stepsAt('production', LATE), { balance: '48만', also: ['2026-12-30', '2027-01-04'] });
  const who = (box: Element) => words(box.querySelector('.mytask-name')!);
  for (const box of Object.values(await show(tasks({ builds: [row] })))) expect(who(box)).toBe('김가상잔금 48만');
  for (const box of Object.values(await show(tasks({ builds: [{ ...row, balance: '' }] })))) expect(who(box)).toBe('김가상신발장');
  for (const box of Object.values(await show(tasks({ builds: [row] }), 'build:9102'))) {
    expect(words(box)).toContain('12/30(수) · 1/4(월)에도 시공합니다.');
  }
});

it('실측과 AS 는 따로 묶고, 방문일 미정은 AS 끝에 온다', async () => {
  const row = (kind: 'measurement' | 'as', id: number, name: string) => ({ id, kind, name, date: '2026-12-28', item: '', address: '', phone: '', tags: [] });
  const schedule = [row('measurement', 1, '실측갑'), row('as', 2, '수리을'), row('measurement', 3, '실측병')];
  const undated = [{ id: 4, kind: 'as' as const, name: '미정정', item: '' }];
  const order = (text: string) => ['실측 2', '실측갑', '실측병', 'AS 2', '수리을', '미정정'].map((word) => text.indexOf(word));
  for (const box of Object.values(await show(tasks({ schedule, undated })))) {
    const places = order(words(box));
    expect(places).not.toContain(-1);
    expect(places).toEqual([...places].sort((a, b) => a - b));
  }
  expect(words((await show(tasks({ schedule: [schedule[0]!] }))).desk)).not.toContain('AS');
});

it('아무 일정도 없으면 없다고 적는다', async () => {
  const { phone, desk } = await show(tasks({}));
  expect([phone, desk].map(words)).toEqual(['잡힌 일정이 없습니다.', '잡힌 일정이 없습니다.']);
});
