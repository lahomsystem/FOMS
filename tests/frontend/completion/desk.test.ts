/** PC 세 칸: 완료 목록 · 자세히 · AS 목록. */

import { expect, it, onTestFinished, vi } from 'vitest';
import { need, press, textOf, textsOf } from '../support/screen';
import { AS_BOX, DETAIL, fill, openAs, openCompletion, order, photos, QUEUE, TODAY, visit } from './completion-screen';

const TITLES = '.foms-cmp-qrow__title';
const SEARCH = '[data-cmp-search]';
const AS_MORE = '[data-cmp-asmore]';
const DETAIL_PHOTOS = `${DETAIL} .foms-cmp-photos__label`;

/** 화면 높이 1000, 세 칸은 위에서 100 자리에 놓인 모니터. */
function placeDesk(root: HTMLElement, zoom: string): void {
  const box = need(root, '.foms-cmp-desk');
  Object.defineProperty(box, 'offsetParent', { value: root });
  vi.spyOn(box, 'getBoundingClientRect').mockReturnValue(new DOMRect(0, 100, 1200, 600));
  vi.stubGlobal('innerHeight', 1000);
  document.documentElement.style.setProperty('--foms-ui-zoom', zoom);
  onTestFinished(() => { document.documentElement.style.removeProperty('--foms-ui-zoom'); });
}

it.each([['1', '888px'], ['1.3', '683px'], ['2', '520px']])(
  '화면을 %s 배로 키워 보아도 세 칸이 화면 아래까지만 온다',
  async (zoom, height) => {
    const { root } = await openCompletion({}, { orders: [order()] });
    placeDesk(root, zoom);

    window.dispatchEvent(new Event('resize'));

    expect(need(root, '.foms-cmp-desk').style.getPropertyValue('--cmp-desk-h')).toBe(height);
  },
);

it('다른 집을 고르면 자세히 칸을 맨 위로 올리고, 보던 집이 그대로면 읽던 자리를 지킨다', async () => {
  const { root } = await openCompletion({}, { orders: [order(), order({ id: 100, customer_name: '둘째 손님' })] });
  const detail = need(root, DETAIL);
  detail.scrollTop = 240;

  await press(root, '[data-cmp-asfilter="set"]');
  expect(detail.scrollTop).toBe(240);
  await press(root, '[data-cmp-pick="100"]');

  expect(detail.scrollTop).toBe(0);
  expect(textOf(root, DETAIL)).toContain('둘째 손님');
});

it('줄을 골라도 목록은 넘겨 보던 자리에 그대로 있다', async () => {
  const { root } = await openCompletion({}, { orders: [order(), order({ id: 100 })] });
  need(root, `${QUEUE} .foms-cmp-scroll`).scrollTop = 130;

  await press(root, '[data-cmp-pick="100"]');

  expect(need(root, `${QUEUE} .foms-cmp-scroll`).scrollTop).toBe(130);
  expect(textsOf(root, `${QUEUE} .is-active ${TITLES}`)).toEqual(['시험손님가 #100']);
});

it.each([['둘째'], ['#77'], ['77']])('"%s" 로 찾으면 고른 날짜와 상관없이 받아 둔 집에서 찾는다', async (word) => {
  const { root } = await openCompletion({}, {
    orders: [order(), order({ id: 77, customer_name: '둘째 손님', this_week: false, construction_iso: '2026-12-01', completed_at: '2026-12-01T10:00:00' })],
  });
  expect(textsOf(root, `${QUEUE} ${TITLES}`)).toEqual(['시험손님가 #101']);

  await fill(root, SEARCH, word, 'input');

  expect(textsOf(root, `${QUEUE} ${TITLES}`)).toEqual(['둘째 손님 #77']);
  expect(textOf(root, `${QUEUE} .foms-cmp-qhead span`)).toBe('1건 · 시공 1 · AS 0');
  expect(textOf(root, DETAIL)).toContain('둘째 손님');
});

it('AS 가 스무 건을 넘으면 스무 건씩 더 보인다', async () => {
  const { root } = await openCompletion({}, { orders: Array.from({ length: 45 }, (_, i) => openAs({ id: 201 + i })) });
  const seen = (): [number, string] => [root.querySelectorAll(`${AS_BOX} ${TITLES}`).length, textOf(root, AS_MORE)];

  expect(seen()).toEqual([20, '25건 더 보기']);
  await press(root, AS_MORE);
  expect(seen()).toEqual([40, '5건 더 보기']);
  await press(root, AS_MORE);

  expect(seen()).toEqual([45, '다 봤습니다']);
  expect(need<HTMLButtonElement>(root, AS_MORE).disabled).toBe(true);
});

it('AS 칸은 전체 · 방문 잡힘 · 재시공으로 갈라 본다', async () => {
  const { root } = await openCompletion({}, {
    orders: [
      openAs(), openAs({ id: 202, as_visit_date: null }),
      order({ id: 203, status: 'AS_COMPLETED', as_completed_date: '2026-12-15', completed_at: '2026-12-15T11:00:00' }),
      order({ id: 104, remake: { label: '문짝', visit_date: '2026-12-22', visit_label: '12/22 (화)' } }),
    ],
  });
  expect(textsOf(root, '[data-cmp-asfilter]')).toEqual(['전체 3', '방문 잡힘 2', '재시공 1']);
  expect(textOf(root, `${AS_BOX} .foms-cmp-qhead__line span`)).toBe('접수 2 · 끝 1');
  expect(textsOf(root, `${AS_BOX} .foms-cmp-qrow__sub`))
    .toEqual(['12-17(목) 방문 · 시험기사가', '방문 날짜 미정 · 시험기사가', '12-15(화) 끝 · 시험기사가']);

  await press(root, '[data-cmp-asfilter="remake"]');

  expect(textsOf(root, `${AS_BOX} ${TITLES}`)).toEqual(['시험손님가 #104']);
  expect(textOf(root, `${AS_BOX} .foms-cmp-qhead__line`)).toBe('재시공진행 1');
});

it('날짜를 고르면 그날 끝난 집만 보이고, 자세히 칸도 그날 첫 집으로 바뀐다', async () => {
  const { root } = await openCompletion({}, {
    orders: [order(), order({ id: 100, customer_name: '어제 손님', construction_iso: '2026-12-15', completed_at: '2026-12-15T15:00:00' })],
    as_visits: [visit({ visit_date: '2026-12-15' })],
  });
  expect(textOf(root, `${QUEUE} .foms-cmp-qhead span`)).toBe('이번 주 3건 · 시공 2 · AS 1');

  await press(root, '[data-cmp-desk-day="2026-12-15"]');

  expect(textsOf(root, `${QUEUE} ${TITLES}`)).toEqual(['어제 손님 #100', '시험손님다 #301']);
  expect(textOf(root, DETAIL)).toContain('어제 손님');
});

it('시공 뒤 AS 가 들어온 집은 완료 칸에서 시공 사진만, AS 칸에서 AS 사진부터 보인다', async () => {
  const both = openAs({
    completed_at: '2026-12-16T10:00:00', construction_photos: [...photos(['가', '나']), ...photos(['고장'], { category: 'as' })],
  });
  const { root } = await openCompletion({}, { orders: [both] });

  expect(textsOf(root, DETAIL_PHOTOS)).toEqual(['시공 사진 2장 · 누르면 화면 가득 크게']);
  await press(root, `${AS_BOX} [data-cmp-pick="201"]`);

  expect(textsOf(root, DETAIL_PHOTOS)).toEqual(['AS 사진 1장 · 누르면 화면 가득 크게', '시공 사진 2장 · 누르면 화면 가득 크게']);
  expect(textOf(root, `${DETAIL} .foms-cmp-memos`)).toContain('문짝이 안 닫힘');
});

it('끝내지 못한 AS 방문을 고르면 다음에 몇 회차를 잡아야 하는지 알려 준다', async () => {
  const { root } = await openCompletion({}, { as_visits: [visit({ verdict: 'unresolved', round: 1, next_round: 2, installer_note: '경첩 부족' })] });

  expect(textOf(root, `${QUEUE} .foms-cmp-vtag`)).toBe('AS 미결 · 사진 0');
  expect(textOf(root, `${DETAIL} .foms-cmp-vgrid`)).toContain('1회차 미결 → 2회차');
  expect(textOf(root, `${DETAIL} .is-next`)).toContain('2회차 AS 방문 날짜를 잡아 주세요');
  expect(textOf(root, `${DETAIL} .foms-cmp-vboxes`)).toContain('경첩 부족');
  expect(textOf(root, DETAIL)).toContain('올라온 사진이 없습니다');
  expect(need(root, `${DETAIL} a.is-push`).getAttribute('href')).toBe('/erp/as?focus_order=301');
});

it.each([
  ['fail', '미완료 · 사진 0', '못 한 까닭', '시공 불가 · 손님 부재 · 시험기사나'],
  ['partial', '미완료 · 사진 0', '이날 끝낸 제품', '일부 시공 · 손님 부재 · 시험기사나'],
  ['redone', '재시공 완료 · 사진 0', '다시 시공한 제품', '손님 부재 · 시험기사나'],
] as const)('다녀온 날의 결과(%s)를 줄과 자세히 칸에 적는다', async (kind, tag, title, sub) => {
  const { root } = await openCompletion({}, { work_days: [visit({ id: 'wd-1', kind, note: '손님 부재' })] });

  expect(textOf(root, `${QUEUE} .foms-cmp-vtag`)).toBe(tag);
  expect(textOf(root, `${QUEUE} .foms-cmp-qrow__sub`)).toBe(sub);
  expect(textOf(root, `${DETAIL} .foms-cmp-vbox`)).toBe(`${title}손님 부재`);
  expect(textOf(root, `${QUEUE} .foms-cmp-qhead span`)).toBe('이번 주 1건 · 시공 1 · AS 0');
});

it.each([
  ['시공 담당이 없는 집에는 영업 담당을 비워 둔다', QUEUE, order({ manager_name: '-' }), '시험기사가', '사진 없음'],
  ['AS 에는 AS 에 가는 기사를 적는다', AS_BOX, openAs({ as_workers: ['시험기사나'] }), '12-17(목) 방문 · 시험기사나', 'AS 접수'],
  ['끝난 AS 에는 시공 사진과 AS 사진을 더해 적는다', AS_BOX,
    openAs({ status: 'AS_COMPLETED', as_completed_date: TODAY, photo_count: 2, as_photo_count: 3 }), '12-16(수) 끝 · 시험기사가', 'AS 끝 · 사진 5'],
])('%s', async (_name, box, home, sub, chip) => {
  const { root } = await openCompletion({}, { orders: [home] });

  expect(textOf(root, `${box} .foms-cmp-qrow__sub`)).toBe(sub);
  expect(textOf(root, `${box} .foms-cmp-qrow .foms-cmp-chip`)).toBe(chip);
});

it('같은 날 끝난 집은 나중에 받은 주문부터 놓는다', async () => {
  const { root } = await openCompletion({}, { orders: [order({ id: 100 }), order({ id: 102 }), order({ id: 101 })] });

  expect(textsOf(root, `${QUEUE} ${TITLES} span`)).toEqual(['#102', '#101', '#100']);
});

it('AS 를 더 펼쳐 보다가 갈라 보면 다시 스무 건부터 보인다', async () => {
  const { root } = await openCompletion({}, { orders: Array.from({ length: 45 }, (_, i) => openAs({ id: 201 + i })) });
  await press(root, AS_MORE);

  await press(root, '[data-cmp-asfilter="set"]');

  expect(root.querySelectorAll(`${AS_BOX} ${TITLES}`)).toHaveLength(20);
});

it('고른 집이 갈라 본 AS 칸에서 빠지면 맨 앞 집을 보인다', async () => {
  const { root } = await openCompletion({}, {
    orders: [order({ id: 301, customer_name: '맨 앞 손님' }), openAs({ completed_at: `${TODAY}T10:00:00` })],
  });
  await press(root, `${AS_BOX} [data-cmp-pick="201"]`);
  expect(textOf(root, `${DETAIL} h2`)).toBe('시험손님나');

  await press(root, '[data-cmp-asfilter="remake"]');

  expect(textOf(root, `${DETAIL} h2`)).toBe('맨 앞 손님');
});

it('날짜를 바꾸면 앞서 고른 집을 풀고 그날 첫 집을 보인다', async () => {
  const { root } = await openCompletion({}, { orders: [order({ customer_name: '맨 앞 손님' }), order({ id: 100 })] });
  await press(root, '[data-cmp-pick="100"]');

  await press(root, `[data-cmp-desk-day="${TODAY}"]`);

  expect(textOf(root, `${DETAIL} h2`)).toBe('맨 앞 손님');
});

it.each([
  ['AS 만 접수된 집이면 AS 사진부터', null, ['AS 사진 0장 · 누르면 화면 가득 크게']],
  ['시공을 끝낸 집이면 시공 사진을', `${TODAY}T10:00:00`, ['시공 사진 0장 · 누르면 화면 가득 크게']],
])('알림으로 온 집이 %s 보인다', async (_name, completed_at, labels) => {
  const { root } = await openCompletion({ focusOrder: '201' }, { orders: [order(), openAs({ completed_at })] });

  expect(textsOf(root, DETAIL_PHOTOS)).toEqual(labels);
});

it('알림으로 온 집이 지난주에 끝났으면 그날 목록을 펼치고, 찾는 말을 적으면 찾은 집으로 바꾼다', async () => {
  const past = { this_week: false, construction_iso: '2026-12-10', completed_at: '2026-12-10T10:00:00' };
  const { root } = await openCompletion({ focusOrder: '90' }, {
    orders: [order({ customer_name: '이번 주 손님' }), order({ id: 91, customer_name: '같은 날 손님', ...past }), order({ id: 90, customer_name: '알림 손님', ...past })],
  });
  expect(textsOf(root, `${QUEUE} ${TITLES}`)).toEqual(['같은 날 손님 #91', '알림 손님 #90']);
  expect(textOf(root, `${DETAIL} h2`)).toBe('알림 손님');

  await fill(root, SEARCH, '이번 주', 'input');

  expect(textOf(root, `${DETAIL} h2`)).toBe('이번 주 손님');
});

it('알림으로 온 집이 두 칸에 없어도 자세히 칸에는 보인다', async () => {
  const { root } = await openCompletion({ focusOrder: '201' }, { orders: [order(), openAs({ this_week: false, as_visit_date: '2027-01-05' })] });

  expect(textsOf(root, `${AS_BOX} ${TITLES}`)).toEqual([]);
  expect(textOf(root, `${DETAIL} h2`)).toBe('시험손님나');
});

it('시공을 끝낸 집에 AS 가 들어오면 완료 줄에도 AS 접수라고 적는다', async () => {
  const { root } = await openCompletion({}, { orders: [openAs({ completed_at: `${TODAY}T10:00:00`, photo_count: 2 })] });

  expect(textsOf(root, `${QUEUE} .foms-cmp-qrow .foms-cmp-chip`)).toEqual(['사진 2', 'AS 접수']);
});

it('사무실에서 완료한 집도 AS 가 들어왔을 때 완료 칸에 남는다', async () => {
  const { root } = await openCompletion({}, { orders: [openAs({ main_done: true })] });

  expect(textsOf(root, `${QUEUE} ${TITLES}`)).toEqual(['시험손님나 #201']);
});

it('AS 칸에는 이번 주에 접수했거나 끝낸 것만 보인다', async () => {
  const { root } = await openCompletion({}, {
    orders: [
      openAs({ as_visit_date: null }), openAs({ id: 202, as_visit_date: null, as_received_date: '2026-12-11' }),
      openAs({ id: 203, status: 'AS_COMPLETED', as_completed_date: '2026-12-11' }),
    ],
  });

  expect(textsOf(root, `${AS_BOX} ${TITLES}`)).toEqual(['시험손님나 #201']);
});

it.each([
  ['2026-12-17', '손잡이 한 개', '12-17(목)', '손잡이 한 개'],
  [null, null, '미정', '없음'],
])('AS 집의 자세히 칸에 언제 가는지와 못 끝낸 것을 적는다 (방문 %s)', async (as_visit_date, remaining_summary, day, left) => {
  const { root } = await openCompletion({}, { orders: [openAs({ as_visit_date, remaining_summary })] });

  expect(textsOf(root, `${DETAIL} .foms-cmp-facts dd`)[0]).toBe(day);
  expect(textsOf(root, `${DETAIL} .foms-cmp-memo__body`)).toEqual(['문짝이 안 닫힘', left]);
});

it('공동 시공한 집은 기사마다 맡은 제품을 한 줄씩 적는다', async () => {
  const { root } = await openCompletion({}, { orders: [order({
    workers: ['시험기사가', '시험기사나'],
    worker_items: [{ name: '시험기사가', items: ['안방장', '신발장'] }, { name: '', items: ['책장'] }],
  })] });

  expect(textsOf(root, `${DETAIL} .foms-cmp-who`)).toEqual(['시험기사가 안방장 · 신발장', '시공자 미정 책장']);
});

const JOINT = {
  construction_photos: photos(['가', '나', '다']),
  worker_items: [{ name: '시험기사가', items: ['안방장'] }, { name: '시험기사나', items: ['신발장'] }],
  photo_groups: [
    { kind: 'worker', name: '시험기사가', note: '안방장', photo_ids: [1, 2] },
    { kind: 'worker', name: '시험기사나', note: '신발장', photo_ids: [] },
    { kind: 'office', name: '사무실', note: '시험사무 님이 올림', photo_ids: [3] },
  ],
} as const;

it('공동 시공한 집의 사진은 시공자마다 묶고, 안 올린 사람도 적는다', async () => {
  const { root } = await openCompletion({}, { orders: [order({ ...JOINT, construction_photos: JOINT.construction_photos } as never)] });

  expect(textsOf(root, `${DETAIL} .foms-cmp-pgroup__head`).map((text) => text.replace(/\s+/g, ''))).toEqual([
    '시험기사가안방장사진2장', '시험기사나신발장사진없음', '사무실시험사무님이올림사진1장',
  ]);
  expect(textsOf(root, `${DETAIL} .foms-cmp-pgroup__none`)).toEqual(['올린 사진이 없습니다']);
  expect(Array.from(root.querySelectorAll(`${DETAIL} .foms-cmp-pgroup [data-index]`), (el) => el.getAttribute('data-index'))).toEqual(['0', '1', '2']);

  await press(root, `${DETAIL} [data-index="2"]`);
  const viewer = document.querySelector('.foms-cmp-viewer') as HTMLElement;
  expect(textsOf(viewer, '.foms-cmp-viewer__who')).toEqual(['사무실 시험사무 님이 올림 · 1/1장']);
  expect(textsOf(viewer, '.foms-cmp-viewer__set > span')).toEqual(['시험기사가 2', '사무실 1']);
  expect(textsOf(viewer, '.foms-cmp-viewer__memo .foms-cmp-who')).toEqual(['시험기사가 안방장', '시험기사나 신발장 사진 없음']);
});

it('일부만 끝낸 날에는 그날 남은 제품도 적는다', async () => {
  const { root } = await openCompletion({}, { work_days: [visit({ id: 'wd-1', kind: 'partial', note: '거실장', remaining: '서랍장' })] });

  expect(textsOf(root, `${DETAIL} .foms-cmp-vbox`)).toEqual(['이날 끝낸 제품거실장', '이날 남은 제품서랍장']);
});

it('여럿이 시공한 집은 목록 줄에 몇 명인지 적는다', async () => {
  const { root } = await openCompletion({}, { orders: [order({ workers: ['시험기사가', '시험기사나'] })] });

  expect(textOf(root, `${QUEUE} .foms-cmp-qrow__sub`)).toBe('2명 · 시험기사가 · 영업 시험영업가');
});

it('함께 맡은 제품 사진은 두 사람 칸에 묶고, 둘 다 사진이 있는 것으로 본다', async () => {
  const [a, b, c] = ['시험기사가', '시험기사나', '시험기사다'];
  const { root } = await openCompletion({}, { orders: [order({
    workers: [a, b, c], worker_items: [{ name: a, items: ['거실장'] }, { name: b, items: ['거실장'] }, { name: c, items: ['신발장'] }],
    photo_count: 2, construction_photos: photos(['p1', 'p2']),
    photo_groups: [
      { kind: 'worker', name: c, people: [c], note: '신발장', photo_ids: [] },
      { kind: 'worker', name: `${a} · ${b}`, people: [a, b], note: '거실장', photo_ids: [1, 2] },
    ],
  })] });

  expect(textsOf(root, `${DETAIL} .foms-cmp-pgroup__head`)).toEqual([`${c}신발장사진 없음`, `${a} · ${b}거실장사진 2장`]);
  await press(root, `${DETAIL} .foms-cmp-pgroup [data-cmp-view]`);
  expect(textsOf(document, '.foms-cmp-who:has(.foms-cmp-who__none)')).toEqual([`${c} 신발장 사진 없음`]);
});
