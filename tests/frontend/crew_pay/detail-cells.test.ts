/** 내역 표의 칸마다 빈 값 · 0 · 음수 · 보류 · 직접 고친 값이 옛것과 똑같이 보이는지 견준다. */

import { expect, it } from 'vitest';
import { need, press, settled } from '../support/screen';
import { cut, delayed } from '../support/server';
import type { Reply } from '../support/server';
import { PANEL, SETTINGS_API, busy, expectSame, line, openPerson, panelNow, replies } from './detail-support';
import { bad, fixToday, good } from './support';
import { day } from './table-support';

fixToday();

const record = { reason: '현장 확인', created_by: '이영희', created_at: '2026-11-20 10:20' };
const DAY_VALUES: Record<string, unknown[]> = {
  units: [undefined, null, 0, '4.5', 4.96, 5, 9],
  min_units: [undefined, null, 5, 7],
  fill: [undefined, null, 0, 15000, -3000],
  fill_auto: [undefined, null, 0, 12000],
  fill_held: [undefined, false, true, '단가가 비었습니다.'],
  fill_overridden: [undefined, false, true],
  fill_entry_id: [undefined, null, 0, 78],
  fill_override_record: [undefined, null, record],
  freight: [undefined, null, 0, 40000, -1],
  freight_auto: [undefined, null, 0, 20000],
  freight_held: [undefined, true, '주소를 못 찾았습니다.'],
  freight_overridden: [undefined, true],
  freight_entry_id: [undefined, 0, 79],
  freight_override_record: [undefined, record],
  freight_region: [undefined, '', '제주'],
  far_km: [undefined, null, 0, 59.9, '75', 101],
  sites: [undefined, [], [31], [31, 32], [{ order_id: 31 }, 32], [99], [null, 31]],
  total: [undefined, null, 0, 320000, -500],
};
const LINE_VALUES: Record<string, unknown[]> = {
  order_id: [31, 32, null, 0],
  item_ref: ['a', 'b', '', null],
  item_name: ['붙박이장', '', null],
  customer_name: ['가나 손님', '', null],
  address: ['경기 수원시 지어낸로 1', '인천  연수구', '제주', '', '   ', null],
  category: ['붙박이', '', null],
  units: ['1.75', 0, null, 3],
  share: ['1.75', 0, null, undefined],
  item_units: ['3.5', 0, null, undefined],
  units_overridden: [undefined, undefined, true],
  shared_units: [undefined, undefined, 17.6],
  shared_people: [2, 1],
  unit_price: [30000, 0, null],
  price_label: [undefined, '1식', ''],
  amount: [105000, 0, null, -2000],
  auto_amount: [undefined, null, 0, 90000],
  total: [undefined, null, 0, 105000],
  overridden: [undefined, true],
  override_entry_id: [undefined, 0, 72],
  override_mode: [undefined, 'AMOUNT', 'UNIT_PRICE'],
  override_record: [undefined, record],
  remake_half: [undefined, true],
  done: [undefined, true],
  regional: [undefined, true],
  with_outsource: [undefined, true],
  name_split: [undefined, true],
  checks: [undefined, [], ['단가 확인', '자수 확인']],
  co_workers: [undefined, [], [{ worker: '김철수', worker_key: 'key-김철수' }]],
  workers_picked: [undefined, true],
  worker_pick_entry_id: [undefined, 73],
  category_picked: [undefined, true],
  category_pick_entry_id: [undefined, 74],
};
const EXTRA_VALUES: Record<string, unknown[]> = {
  label: ['사다리차', ''], qty: [1, '1.5', 0, null], amount: [30000, 0, null, -100], order_id: [31, 32, null, 99], item_ref: ['a', 'b', null],
  reason: [undefined, '골목이 좁음', ''], entry_id: [undefined, 0, 76], unit_price: [undefined, 30000],
};

/** 같은 씨앗이면 늘 같은 자료가 나온다. */
function picker(seed: number): (choices: Record<string, unknown[]>) => object {
  let now = seed;
  return (choices) => Object.fromEntries(Object.entries(choices).map(([name, values]) => {
    now = (now * 1103515245 + 12345) % 2147483648;
    return [name, values[Math.floor((now / 2147483648) * values.length)]];
  }));
}

function mixedDays(seed: number): object[] {
  const pick = picker(seed);
  return Array.from({ length: 24 }, (_none, at) => day(`2026-11-${String(at + 1).padStart(2, '0')}`, {
    ...pick(DAY_VALUES),
    lines: Array.from({ length: at % 4 }, () => line(pick(LINE_VALUES))),
    extras: Array.from({ length: at % 3 }, () => pick(EXTRA_VALUES)),
    pending: at % 5 === 0 ? [{ order_id: 33, item_ref: 'd', item_name: '드레스룸' }] : undefined,
    as_lines: at % 6 === 0 ? [{ order_id: 32, cycle_id: 'as-1', address: '경기 수원시 지어낸로 4', amount: at ? 30000 : null, worker: '홍길동' }] : undefined,
  }));
}

it.each([[1, false], [2, false], [3, false], [4, true], [5, true]])('갖가지 값을 섞은 날들 %i, 마감한 달: %s', async (seed, closed) => {
  const { seen } = await expectSame(() => ({ isAdmin: true, replies: replies({ closed, people: [busy({ days: mixedDays(seed) })] }) }), async (opened) => {
    await openPerson(opened);
    return need(opened.root, PANEL).querySelectorAll('.s-ipp-det tr').length;
  });
  expect(seen).toBeGreaterThan(40);
});

const near = (extra: object = {}): object => day('2026-11-10', { far_km: 70, freight: 0, sites: [31], lines: [line()], ...extra });
const version = (from: string | null, freeKm?: number | null): object => ({ effective_date: from, freight: freeKm === undefined ? undefined : { free_km: freeKm } });
const freightText = (root: HTMLElement): string => Array.from(root.querySelectorAll(`${PANEL} .s-ipp-det .s-ipp-small`), (node) => node.textContent ?? '')
  .find((text) => text.includes('70km')) ?? '';

it.each<[string, unknown, string]>([
  ['단가표 하나', [version('2026-01-01', 60)], ' · 60km 미만'],
  ['그날부터 쓰는 단가표', [version('2026-01-01', 60), version('2026-11-10', 90)], ' · 90km 미만'],
  ['아직 시작하지 않은 단가표', [version('2026-01-01', 60), version('2026-11-11', 90)], ' · 60km 미만'],
  ['늦은 표가 먼저 온 때', [version('2026-12-01', 90), version('2026-01-01', 60)], ' · 90km 미만'],
  ['운임 없는 거리가 0', [version('2026-01-01', 0)], ''],
  ['운임 없는 거리가 빈 표', [version('2026-01-01', null)], ' · 80km 미만'],
  ['운임 칸이 없는 표', [version('2026-01-01')], ' · 80km 미만'],
  ['시작일이 빈 표', [version(null, 60)], ' · 60km 미만'],
  ['단가표 없음', [], ' · 80km 미만'],
  ['단가표 칸이 없음', undefined, ' · 80km 미만'],
])('운임 없는 거리: %s', async (_name, prices, ending) => {
  const settings: Reply = () => good({ version: 1, settings: { price_versions: prices } });
  const { seen } = await expectSame(() => ({ replies: replies({ people: [busy({ days: [near()] })] }, { [`GET ${SETTINGS_API}`]: settings }) }), async (opened) => {
    await openPerson(opened);
    return freightText(opened.root);
  });
  expect(seen).toBe(`70km · 수원시${ending}`);
});

it.each<[string, () => Reply]>([
  ['거절', () => () => bad(500, '설정을 못 읽었습니다.')],
  ['끊김', () => () => cut],
])('설정을 못 받으면 거리만 보이고 다시 청하지 않는다: %s', async (_name, settings) => {
  const { requests } = await expectSame(() => ({ replies: replies({ people: [busy({ days: [near()] })] }, { [`GET ${SETTINGS_API}`]: settings() }) }), async (opened) => {
    await openPerson(opened);
    await press(opened.root, '[data-settlement-ip-pclose]');
    await openPerson(opened);
    return freightText(opened.root);
  });
  expect(requests.filter(({ path }) => path === SETTINGS_API)).toHaveLength(1);
});

it.each([true, false])('설정이 늦게 오면 그때 다시 그린다. 그새 창을 닫았는가: %s', async (isClosed) => {
  let late = delayed();
  const { seen } = await expectSame(() => {
    late = delayed();
    return { replies: replies({ people: [busy({ days: [near(), near({ day: '2026-11-11' })] })] }, { [`GET ${SETTINGS_API}`]: () => late.reply }) };
  }, async (opened) => {
    await openPerson(opened);
    const before = freightText(opened.root);
    if (isClosed) await press(opened.root, '[data-settlement-ip-pclose]');
    late.send(good({ version: 1, settings: { price_versions: [version('2026-01-01', 60)] } }));
    await settled();
    return [before, freightText(opened.root), panelNow(opened)];
  });
  expect((seen as string[]).slice(0, 2)).toEqual(['70km · 수원시', isClosed ? '' : '70km · 수원시 · 60km 미만']);
});

it.each<[string, object, string]>([
  ['고치지 않은 자수', {}, '15.6자를 2명이 나눔'],
  ['고친 자수', { units: 8.8, units_overridden: true, shared_units: 17.6, shared_people: 2 }, '17.6자를 2명이 나눔'],
  ['같이 한 분만 고친 자수', { shared_units: 17.8, shared_people: 2 }, '17.8자를 2명이 나눔'],
  ['고친 뒤의 합을 모름', { units: 8.8, units_overridden: true }, ''],
])('나누기 전 자수: %s', async (_name, change, text) => {
  const one = line({ units: 7.8, item_units: 15.6, share: 7.8, ...change });
  const { seen } = await expectSame(() => ({ replies: replies({ people: [busy({ days: [day('2026-11-10', { lines: [one] })] })] }) }), async (opened) => {
    await openPerson(opened);
    return opened.root.querySelector(`${PANEL} .s-ipp-det .s-ipp-split`)?.textContent ?? '';
  });
  expect(seen).toBe(text);
});
