/** 휴대폰 현황판의 월간 달력과 그날 현장 시트. */

import { expect, onTestFinished, test, vi } from 'vitest';
import { cut, delayed, json } from '../../support/server';
import { need, press, settled, textOf, textsOf } from '../../support/screen';
import { DAY, MONTH, SHEET, dayAnswer, leave, openTower, swapped } from './tower-screen';

const LAST_DAY = '[data-iso="2026-06-30"]';
const LIST = '[data-foms-day-ops-list]';
const NEXT_MONTH = '[aria-label="다음달"]';

function mineOnly(detail: object | null): void {
  document.dispatchEvent(new CustomEvent('foms:erp-mine-only-changed', { detail }));
}

function activeDays(root: HTMLElement): (string | undefined)[] {
  return Array.from(root.querySelectorAll<HTMLElement>('.foms-tower__cal-cell.is-active'), (cell) => cell.dataset.iso);
}

function escape(root: HTMLElement): void {
  need(root, SHEET).dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
}

test('날짜를 누르면 그날 현장 시트를 연다', async () => {
  const { root, server } = await openTower();
  await press(root, LAST_DAY);

  expect(server.requests.map(({ path, query }) => [path, query])).toEqual([
    ['/erp/dashboard/field-ops', { date: '2026-06-30', field: 'all' }],
  ]);
  expect(need(root, SHEET).hidden).toBe(false);
  expect(document.body.classList.contains('foms-tower-sheet-open')).toBe(true);
  expect(activeDays(root)).toEqual(['2026-06-30']);
  expect(document.activeElement).toBe(need(root, '.foms-tower__sheet-icon[data-foms-sheet-close]'));
  expect(textOf(root, LIST)).toBe('현장 목록');
  expect(need(root, LIST).classList.contains('is-loading')).toBe(false);
  expect(textOf(root, '[data-foms-day-title]')).toBe('6월 30일 (화)');
  expect(textOf(root, '[data-foms-day-amount]')).toBe('500만원');
  expect(need(root, '[data-foms-day-today]').hidden).toBe(true);
  expect(textOf(root, '[data-foms-day-queue]')).toBe('작업 목록에서 4건 보기 →');
  expect(need(root, '[data-foms-day-queue]').getAttribute('href')).toBe('/erp/dashboard?date=2026-06-30');
  expect(textsOf(root, '[data-foms-tabcount]')).toEqual(['3', '4', '3', '0', '1']);
});

test('하루 넘기면 달이 바뀌어도 다음 날을 받고, 종류를 고르면 그 종류만 받는다', async () => {
  const { root, server } = await openTower();
  await press(root, LAST_DAY);
  await press(root, '[aria-label="다음날"]');
  await press(root, '[data-foms-day-tab="as"]');

  expect(server.sentTo(DAY).slice(1).map(({ query }) => query)).toEqual([
    { date: '2026-07-01', field: 'all' },
    { date: '2026-07-01', field: 'as' },
  ]);
  expect(activeDays(root)).toEqual(['2026-07-01']);
  expect(need(root, '[data-foms-day-tab="as"]').getAttribute('aria-selected')).toBe('true');
  expect(need(root, '[data-foms-day-tab="all"]').getAttribute('aria-selected')).toBe('false');

  await press(root, LAST_DAY);
  expect(server.sentTo(DAY)[3]!.query).toEqual({ date: '2026-06-30', field: 'all' });
  expect(need(root, '[data-foms-day-tab="all"]').classList.contains('is-active')).toBe(true);
});

test('먼저 누른 날의 답이 늦게 와도 나중에 누른 날을 보여 준다', async () => {
  const { root, server } = await openTower();
  const first = delayed();
  const second = delayed();
  server.on(DAY, ({ query }) => (query.date === '2026-06-30' ? first.reply : second.reply));
  await press(root, LAST_DAY);
  await press(root, '[aria-label="다음날"]');

  first.send(json(dayAnswer({ html: '<p>먼저 누른 날</p>' })));
  await settled();
  expect(textOf(root, LIST)).not.toBe('먼저 누른 날');
  expect(need(root, LIST).classList.contains('is-loading')).toBe(true);

  second.send(json(dayAnswer({ html: '<p>나중에 누른 날</p>' })));
  await settled();
  expect(textOf(root, LIST)).toBe('나중에 누른 날');
  expect(need(root, LIST).classList.contains('is-loading')).toBe(false);
});

test.each([['닫기 단추', false], ['Esc', true]])('%s로 시트를 닫으면 누른 날짜로 돌아간다', async (_name, byKey) => {
  const { root } = await openTower();
  await press(root, LAST_DAY);
  if (byKey) escape(root);
  else await press(root, '.foms-tower__sheet-icon[data-foms-sheet-close]');

  expect(need(root, SHEET).hidden).toBe(true);
  expect(document.body.classList.contains('foms-tower-sheet-open')).toBe(false);
  expect(activeDays(root)).toEqual([]);
  expect(document.activeElement).toBe(need(root, LAST_DAY));
});

test('달을 넘기면 달력만 바꾸고, 막힌 단추는 아무것도 받지 않는다', async () => {
  const { root, server } = await openTower();
  await press(root, '[aria-label="지난달"]');
  expect(server.requests).toEqual([]);

  await press(root, NEXT_MONTH);
  expect(server.sentTo(MONTH).map(({ query }) => query)).toEqual([{ month: '2026-07' }]);
  expect(need(root, '[data-foms-cal]').dataset.month).toBe('2026-07');
  expect(need(root, '[data-foms-cal-root]').classList.contains('is-loading')).toBe(false);
});

test.each([
  ['연결이 끊기면', () => cut],
  ['서버가 거절하면', () => json({ success: false, error: '권한이 없습니다.' }, 403)],
])('%s 보던 달력과 목록을 그대로 두고 콘솔에 남긴다', async (_name, reply) => {
  const warned = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
  onTestFinished(() => { warned.mockRestore(); });
  const { root, server } = await openTower();
  server.on(MONTH, reply);
  server.on(DAY, reply);
  await press(root, NEXT_MONTH);
  await press(root, LAST_DAY);

  expect(need(root, '[data-foms-cal]').dataset.month).toBe('2026-06');
  expect(textOf(root, LIST)).toBe('불러오는 중…');
  expect(root.querySelectorAll('.is-loading')).toHaveLength(0);
  expect(warned.mock.calls).toEqual([
    ['[mobile-tower] load failed', '/erp/dashboard/field-calendar?month=2026-07'],
    ['[mobile-tower] load failed', '/erp/dashboard/field-ops?date=2026-06-30&field=all'],
  ]);
});

test('내 작업만 보기를 켜고 끄면 보던 달과 열린 시트를 다시 받는다', async () => {
  const { root, server } = await openTower();
  mineOnly({ active: true });
  await settled();
  expect(server.requests.map(({ query }) => query)).toEqual([{ month: '2026-06', tower_mine: '1' }]);
  expect(need(root, SHEET).dataset.towerMine).toBe('1');

  await press(root, LAST_DAY);
  mineOnly({ active: false });
  await settled();
  expect(server.requests.slice(1).map(({ query }) => query)).toEqual([
    { date: '2026-06-30', field: 'all', tower_mine: '1' },
    { month: '2026-06' },
    { date: '2026-06-30', field: 'all' },
  ]);
  expect(need(root, SHEET).dataset.towerMine).toBe('0');
});

test('내 작업만 본 채로 열면 처음부터 내 것만 받는다', async () => {
  const { root, server } = await openTower({ mine: true });
  await press(root, LAST_DAY);
  expect(server.sentTo(DAY)[0]!.query.tower_mine).toBe('1');
});

test('신호에 값이 없으면 내 작업만 보기 단추에 물어본다', async () => {
  vi.stubGlobal('FOMS_ERP_MINE_ONLY', { isActive: () => true });
  const { root } = await openTower();
  need(root, SHEET).dataset.towerMine = '0';
  mineOnly(null);
  await settled();
  expect(need(root, SHEET).dataset.towerMine).toBe('1');
});

test('같은 현황판에서 신호가 거듭 와도 한 번만 움직이고, 준비됐다고 적어 둔다', async () => {
  const { root, server } = await openTower();
  swapped();
  swapped();
  await press(root, LAST_DAY);
  expect(server.sentTo(DAY)).toHaveLength(1);
  // 준비되기 전에 누른 날짜를 다시 눌러 주는 셸의 스크립트가 읽는다.
  expect(root.getAttribute('data-foms-tower-bound')).toBe('1');
});

test('시트를 연 채 다른 화면으로 가면 화면 잠금을 풀고, 떠난 현황판은 더 받지 않는다', async () => {
  const { root, server } = await openTower();
  await press(root, LAST_DAY);
  leave(root);
  expect(document.body.classList.contains('foms-tower-sheet-open')).toBe(false);

  mineOnly({ active: true });
  await settled();
  expect(server.requests).toHaveLength(1);
});
