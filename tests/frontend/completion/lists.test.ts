/** 목록을 받아 오는 일: 기간 · 고르는 칸 · 탭 숫자 · 더 보기. */

import { expect, it } from 'vitest';
import { need, press, textOf, textsOf } from '../support/screen';
import { cut, json } from '../support/server';
import type { Reply, Server } from '../support/server';
import { fill, LIST, listAnswer, openAs, openCompletion, order, PHONE_LIST, QUEUE, TODAY, visit } from './completion-screen';

const MORE = '[data-cmp-more]';
const ROWS = `${PHONE_LIST} .foms-cmp-row__name`;
const OPTIONS = { workers: ['시험기사가', '시험기사나'], managers: ['시험영업가'] };

function periods(server: Server): (string | undefined)[] {
  return server.sentTo(LIST).map((sent) => sent.query.period);
}

const visitsOn = (...days: string[]) => days.map((day, i) => visit({ id: `asv-${i}`, order_no: day, visit_date: day }));

it.each([
  ['일요일', '2026-12-20', ['2026-12-20', '2026-12-14']],
  ['월요일', '2026-12-21', ['2026-12-27', '2026-12-21']],
])('이번 주는 월요일부터 일요일까지다 (오늘이 %s)', async (_name, today, seen) => {
  const { root } = await openCompletion({}, {
    today, as_visits: visitsOn('2026-12-13', '2026-12-14', '2026-12-20', '2026-12-21', '2026-12-27', '2026-12-28'),
  });

  expect(textsOf(root, `${QUEUE} .foms-cmp-qrow__title span`)).toEqual(seen);
});

it.each([
  ['PC', '[data-cmp-desk-day-pick]'],
  ['폰', '[data-cmp-day-pick]'],
])('%s 달력에서 받아 둔 30일보다 앞선 날을 고를 때만 지난 것을 더 받는다', async (_name, calendar) => {
  const { root, server } = await openCompletion();

  await fill(root, calendar, '2026-11-16');
  expect(periods(server)).toEqual(['recent']);
  await fill(root, calendar, '2026-11-15');
  await fill(root, calendar, '2026-11-14');

  expect(periods(server)).toEqual(['recent', 'older']);
});

it('시공 기사를 고르면 그 기사 것만 다시 받고, 고르는 칸의 이름은 줄지 않는다', async () => {
  const { root, server } = await openCompletion({}, ({ query }) => (
    listAnswer({ options: query.worker ? { workers: ['시험기사나'], managers: [] } : OPTIONS })
  ));

  await fill(root, '[data-cmp-worker]', '시험기사나');

  expect(server.sentTo(LIST)[1]?.query).toEqual({ period: 'recent', worker: '시험기사나' });
  const picks = Array.from(root.querySelectorAll<HTMLSelectElement>('[data-cmp-worker]'));
  expect(picks.map((pick) => pick.value)).toEqual(['시험기사나', '시험기사나']);
  expect(textsOf(root, '[data-cmp-worker] option')).toEqual(['전체', ...OPTIONS.workers, '전체', ...OPTIONS.workers]);
  await fill(root, '[data-cmp-manager]', '시험영업가');
  expect(server.sentTo(LIST)[2]?.query).toEqual({ period: 'recent', worker: '시험기사나', manager: '시험영업가' });
});

it('찾는 말을 들고 들어오면 기간 없이 찾고, 더 볼 것이 없으니 더 보기를 감춘다', async () => {
  const { root, server } = await openCompletion({ view: 'field', search: '시험손님' }, { orders: [order()] });

  expect(server.sentTo(LIST)[0]?.query).toEqual({ q: '시험손님' });
  expect(need(root, MORE).hidden).toBe(true);
});

it('더 보기를 누르면 지난 것을 이어 붙이고 단추를 감춘다', async () => {
  const past = order({ id: 90, customer_name: '지난 손님', construction_iso: '2026-11-02', completed_at: '2026-11-02T15:00:00', this_week: false });
  const { root } = await openCompletion({ view: 'field' }, ({ query }) => (
    listAnswer({ orders: query.period === 'older' ? [past] : [order({ completed_at: '2026-12-15T15:00:00', construction_iso: '2026-12-15' })] })
  ));
  expect(textsOf(root, ROWS)).toEqual(['시험손님가']);

  await press(root, MORE);

  expect(textsOf(root, ROWS)).toEqual(['시험손님가', '지난 손님']);
  expect(need(root, MORE).hidden).toBe(true);
});

it.each([
  ['field', { today: false, done: false, as: true, remake: true }],
  ['sales', { week: true, as: true, remake: true, done: false }],
] as const)('더 보기는 끝난 것이 보이는 탭에만 둔다 (%s)', async (view, hidden) => {
  const { root } = await openCompletion({ view });

  for (const [tab, isHidden] of Object.entries(hidden)) {
    await press(root, `[data-tab="${tab}"]`);
    expect([tab, need(root, MORE).hidden]).toEqual([tab, isHidden]);
  }
});

it('탭마다 몇 집인지 적고, 고른 탭의 집만 보인다', async () => {
  const { root } = await openCompletion({ view: 'sales' }, {
    orders: [order(), order({ id: 102, customer_name: '이달 초 손님', this_week: false, completed_at: '2026-12-02T10:00:00', construction_iso: '2026-12-02' }), openAs()],
  });
  expect(textsOf(root, '[data-cmp-tabs] .foms-cmp-tab__num')).toEqual(['1', '1', '0', '2']);

  await press(root, '[data-tab="done"]');

  expect(textsOf(root, ROWS)).toEqual(['시험손님가', '이달 초 손님']);
  expect(need(root, '[data-tab="done"]').getAttribute('aria-pressed')).toBe('true');
});

it('시공 기사의 첫 화면은 오늘 끝낸 집을 아래 날짜별 목록에 또 적지 않는다', async () => {
  const { root } = await openCompletion({ view: 'field' }, {
    orders: [order(), order({ id: 100, customer_name: '어제 손님', completed_at: '2026-12-15T15:00:00', construction_iso: '2026-12-15' })],
    as_visits: [visit()],
  });

  expect(textsOf(root, `${PHONE_LIST} .foms-cmp-card__no`)).toEqual(['#101']);
  expect(textsOf(root, ROWS)).toEqual(['시험손님다#301', '어제 손님']);
});

it('관리자가 폰에서 날짜를 고르면 그날 것만 보이고, 날짜 단추에 몇 건인지 적는다', async () => {
  const { root } = await openCompletion({}, {
    orders: [order(), order({ id: 100, completed_at: '2026-12-15T15:00:00', construction_iso: '2026-12-15' })],
    as_visits: [visit({ visit_date: '2026-12-15' })],
  });
  expect(textsOf(root, `${PHONE_LIST} .foms-cmp-day`).slice(0, 4)).toEqual(['전체 이번 주', '오늘 1건', '어제 2건', '14 월 0건']);

  await press(root, `${PHONE_LIST} [data-cmp-day="2026-12-15"]`);

  expect(textsOf(root, ROWS)).toEqual(['시험손님가#100', '시험손님다#301']);
  expect(textOf(root, `${PHONE_LIST} .foms-cmp-day.is-active`)).toBe('어제 2건');
});

it.each([
  ['boss', '시공 7곳 가운데 4곳이 완료됐습니다'],
  ['field', '이번 주 7곳 가운데 4곳이 끝났습니다'],
] as const)('이번 주에 몇 곳을 끝냈는지 알려 준다 (%s)', async (view, words) => {
  const { root } = await openCompletion({ view }, { week: { total: 7, done: 4, as: 1, left: 3, label: '12/14 ~ 12/20' } });

  expect(textOf(root, '[data-cmp-ring]')).toContain(words);
  expect(textOf(root, '[data-cmp-ring]')).toContain('12/14 ~ 12/20');
});

it.each<[string, Reply, string]>([
  ['서버가 거절하면', () => json({ success: false }, 500), '목록을 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.'],
  ['인터넷이 끊기면', () => cut, '목록을 불러오는 중 문제가 생겼습니다.'],
])('목록을 받다가 %s 빈 화면 대신 까닭을 적는다', async (_name, reply, words) => {
  const { root } = await openCompletion({}, reply);

  expect(textOf(root, PHONE_LIST)).toBe(words);
});

it('PC 머리에 오늘 끝난 집 수를 적는다', async () => {
  const { root } = await openCompletion({}, { orders: [order(), order({ id: 100, completed_at: `${TODAY}T09:00:00` }), openAs()] });

  expect(textOf(root, '[data-cmp-today-count]')).toBe('오늘 끝남 2건');
});

it.each([
  ['PC', '[data-cmp-desk-day-pick]', '[data-cmp-desk-day].is-active', '11-16 월 0건'],
  ['폰', '[data-cmp-day-pick]', '[data-cmp-day].is-active', '11-16 월 0건'],
])('%s 달력에서 먼 날을 고르면 그날 단추가 생겨 어느 날을 보는지 알려 준다', async (_name, calendar, button, words) => {
  const { root } = await openCompletion();

  await fill(root, calendar, '2026-11-16');

  expect(textsOf(root, button)).toEqual([words]);
});

it('지난 것을 받아 둔 채 시공 기사를 고르면 앞서 받은 지난 것은 치운다', async () => {
  const past = order({ id: 90, construction_iso: '2026-11-02', completed_at: '2026-11-02T15:00:00', this_week: false });
  const { root } = await openCompletion({}, ({ query }) => (
    query.period === 'older' ? listAnswer({ orders: [past], as_visits: visitsOn('2026-11-02') }) : listAnswer({ options: OPTIONS })
  ));
  await fill(root, '[data-cmp-desk-day-pick]', '2026-11-02');
  expect(textsOf(root, `${QUEUE} .foms-cmp-qrow__title span`)).toEqual(['#90', '2026-11-02']);

  await fill(root, '[data-cmp-worker]', '시험기사나');

  expect(textsOf(root, `${QUEUE} .foms-cmp-qrow__title span`)).toEqual([]);
});

it('AS 를 끝낸 날을 모르는 집은 끝난 것에 한 번만 적는다', async () => {
  const { root } = await openCompletion({ view: 'field' }, { orders: [order({ status: 'AS_COMPLETED', as_completed_date: null })] });

  await press(root, '[data-tab="done"]');

  expect(textsOf(root, ROWS)).toEqual(['시험손님가']);
});

it('오늘 끝낸 AS 는 시공이 이번 주가 아니었어도 관리자 폰의 AS 묶음에 보인다', async () => {
  const { root } = await openCompletion({}, {
    orders: [openAs({ status: 'AS_COMPLETED', as_completed_date: TODAY, this_week: false }), openAs({ id: 202 })],
  });

  expect(textsOf(root, `${PHONE_LIST} .is-as-top .foms-cmp-row__name`)).toEqual(['시험손님나#202', '시험손님나#201']);
});

it('진행 중인 재시공이 없으면 시공 기사의 첫 화면에 재시공 묶음을 두지 않는다', async () => {
  const { root } = await openCompletion({ view: 'field' });

  expect(textsOf(root, `${PHONE_LIST} h2`)).toEqual(['오늘 끝낸 것', '끝난 것', '가야 할 AS']);
});

it('PC 와 폰의 달력에서는 아직 오지 않은 날을 고를 수 없다', async () => {
  const { root } = await openCompletion();

  const calendars = Array.from(root.querySelectorAll('[data-cmp-desk-day-pick], [data-cmp-day-pick]'));

  expect(calendars.map((calendar) => calendar.getAttribute('max'))).toEqual([TODAY, TODAY]);
});

it('영업의 첫 화면은 이번 주에 끝난 고객을 최근에 끝난 집부터 보인다', async () => {
  const { root } = await openCompletion({ view: 'sales' }, {
    orders: [
      order({ customer_name: '그제 손님', construction_iso: '2026-12-14' }), order({ customer_name: '오늘 손님' }),
      order({ customer_name: '어제 손님', construction_iso: '2026-12-15' }),
    ],
  });

  expect(textsOf(root, `${PHONE_LIST} .foms-cmp-card__name`)).toEqual(['오늘 손님', '어제 손님', '그제 손님']);
});

it('관리자 폰의 AS 줄에 언제 누가 무엇을 고치러 가는지 적는다', async () => {
  const { root } = await openCompletion({}, { orders: [openAs({ as_workers: ['시험기사나'] }), openAs({ id: 202, as_visit_date: null })] });

  expect(textsOf(root, `${PHONE_LIST} .is-as-top .foms-cmp-row__sub`))
    .toEqual(['12-17 방문 · 시험기사나 · 문짝이 안 닫힘', '방문 날짜 미정 · 시험기사가 · 문짝이 안 닫힘']);
});

it('오늘 시공을 끝낸 집은 재시공과 AS 가 함께 걸려 있어도 시공 기사의 오늘 목록에 보인다', async () => {
  const { root } = await openCompletion({ view: 'field' }, {
    orders: [openAs({ completed_at: `${TODAY}T10:00:00`, remake: { label: '문짝' } })],
  });

  expect(textOf(root, `${PHONE_LIST} .foms-cmp-sec-head`)).toBe('오늘 끝낸 것1건');
});
