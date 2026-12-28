/** 기간 고르기. 서버에 어떤 기간을 묻는지와 화면에 적히는 기간 글을 본다. */

import { describe, expect, it } from 'vitest';
import { need, press, settled, textOf } from '../support/screen';
import type { Server } from '../support/server';
import { AGGREGATES, day, openSummary } from './summary-screen';

const asked = (server: Server): string[] => server.sentTo(AGGREGATES).map(({ query }) => (
  `${query.date_from}~${query.date_to} ${query.granularity}`));

async function pickDates(shell: HTMLElement, from: string, to: string): Promise<void> {
  const [start, end] = ['from', 'to'].map((name) => need<HTMLInputElement>(shell, `[data-settlement-date-${name}]`));
  start!.value = from;
  end!.value = to;
  end!.dispatchEvent(new Event('change', { bubbles: true }));
  await settled();
}

describe('빠른 선택', () => {
  it('처음에는 이번 달을 날마다 묻는다', async () => {
    const { shell, server } = await openSummary();
    expect(asked(server)).toEqual(['2026-12-01~2026-12-31 day']);
    expect(shell.dataset.settlementDateRange).toBe('2026-12-01..2026-12-31');
  });

  it.each([
    { now: '2026-12-16T01:30:00Z', preset: 'last_month', sent: '2026-11-01~2026-11-30 day' },
    { now: '2028-03-31T01:30:00Z', preset: 'last_month', sent: '2028-02-01~2028-02-29 day' },
    { now: '2027-01-31T01:30:00Z', preset: 'last_3_months', sent: '2026-11-01~2027-01-31 week' },
    { now: '2026-12-16T01:30:00Z', preset: 'this_year', sent: '2026-01-01~2026-12-31 month' },
  ])('$now 에 $preset 단추를 누르면 $sent 로 묻는다', async ({ now, preset, sent }) => {
    const { shell, server } = await openSummary({ now });
    await press(shell, `[data-settlement-preset="${preset}"]`);
    expect(asked(server).pop()).toBe(sent);
  });
});

describe('직접 고른 기간', () => {
  it.each([
    { from: '2026-10-01', to: '2026-12-01', sent: '2026-10-01~2026-12-01 day' },
    { from: '2026-10-01', to: '2026-12-02', sent: '2026-10-01~2026-12-02 week' },
    { from: '2026-08-01', to: '2026-11-28', sent: '2026-08-01~2026-11-28 week' },
    { from: '2026-08-01', to: '2026-11-29', sent: '2026-08-01~2026-11-29 month' },
    { from: '2026-01-01', to: '2027-01-01', sent: '2026-01-01~2027-01-01 month' },
  ])('$from 부터 $to 까지 고르면 $sent 로 묻는다', async ({ from, to, sent }) => {
    const { shell, server } = await openSummary();
    await pickDates(shell, from, to);
    expect(asked(server).pop()).toBe(sent);
  });

  it.each([
    { from: '2026-12-10', to: '', message: '시작일과 종료일을 모두 고르세요.' },
    { from: '2026-12-10', to: '2026-12-09', message: '시작일이 종료일보다 뒤입니다.' },
    { from: '2026-01-01', to: '2027-01-02', message: '기간은 최대 366일까지 고를 수 있습니다.' },
  ])('$from 부터 "$to" 까지는 묻지 않고 "$message" 라고 알린다', async ({ from, to, message }) => {
    const { shell, server } = await openSummary();
    await pickDates(shell, from, from);
    const before = server.requests.length;
    await pickDates(shell, from, to);
    expect(textOf(shell, '[data-settlement-range-error]')).toBe(message);
    expect(need(shell, '[data-settlement-range-error]').hidden).toBe(false);
    expect(server.requests).toHaveLength(before);
    await pickDates(shell, '2026-12-01', '2026-12-05');
    expect(need(shell, '[data-settlement-range-error]').hidden).toBe(true);
  });

  it('바뀐 기간은 다른 탭에도 한 번씩만 알린다', async () => {
    const { shell } = await openSummary();
    const seen: Array<string | null> = [];
    const setAttribute = shell.setAttribute.bind(shell);
    shell.setAttribute = (name: string, value: string) => {
      if (name === 'data-settlement-date-range') seen.push(value);
      setAttribute(name, value);
    };
    await press(shell, '[data-settlement-preset="last_month"]');
    await press(shell, '[data-settlement-granularity="week"]');
    expect(seen).toEqual(['2026-11-01..2026-11-30']);
  });
});

it('묶는 단위를 바꾸면 같은 기간으로 다시 묻고, 같은 단위를 또 누르면 묻지 않는다', async () => {
  const { shell, server } = await openSummary();
  await press(shell, '[data-settlement-granularity="week"]');
  await press(shell, '[data-settlement-granularity="week"]');
  expect(asked(server)).toEqual(['2026-12-01~2026-12-31 day', '2026-12-01~2026-12-31 week']);
});

describe('화면에 적는 기간', () => {
  it.each([
    { from: '2026-12-01', to: '2026-12-31', name: '12월' },
    { from: '2026-08-01', to: '2026-10-31', name: '8~10월' },
    { from: '2026-12-03', to: '2026-12-16', name: '12월 3일~12월 16일' },
    { from: '2025-02-01', to: '2025-02-28', name: '25년 2월' },
    { from: '2025-12-01', to: '2026-01-31', name: '25년 12월~26년 1월' },
  ])('$from ~ $to 는 "$name" 이라고 적는다', async ({ from, to, name }) => {
    const { shell } = await openSummary({ data: { range: { date_from: from, date_to: to }, forecast: { buckets: [day(1, 1)] } } });
    await press(shell, '[data-settlement-compare]');
    expect(textOf(shell, '[data-settlement-main-sub]')).toBe(`${name} 일별 · 시공일 기준 · 출고가`);
  });

  it('조회 기간은 첫날과 마지막 날을 모두 넣어 날수를 센다', async () => {
    const { shell } = await openSummary();
    expect(textOf(shell, '[data-settlement-range]')).toMatch(/^조회 2026년 12월 1일 ~ 12월 31일 \(31일\) · 비교 대상 /);
  });
});
