import { expect, it } from 'vitest';
import type { Stats } from '../../../frontend/production_materials/stats/types';
import { API, good, json, notJson, offline, stats } from './admin-screen';

const ROUTE = `GET ${API}/stats`;

const heavy = { order_id: 901, url: '/erp/production?order=901', customer: '시험손님가', family: '붙박이장', drawing_no: 2, total: 1234.56, avg: 8, diff_pct: 32, by: '시험직원가' };
const model = { pill: '18T 시험판', pill_kind: 'name', pill_class: 'k-mdf18', model: '시험 A-01', qty: 12.5, unit: '장', show_unit: false };
const family = { name: '붙박이장', sheets: 1200, per_sheet: { 1: 3.25 }, etc: 0.5, per_meter: 2, over: 1 };

function answer(values: Partial<Stats> = {}): Stats {
  return {
    period: { kind: 'month', month: 12, label: '12월' },
    coverage: { total: 1200, done: 900, pct: 75 },
    kpis: [
      { name: '18T 시험판', unit: '장', total: 1234.56, change_pct: 12 }, { name: '시험 엣지', unit: 'm', total: 0, change_pct: -3 },
      { name: '시험 유리', unit: '', total: 5, change_pct: 0 }, { name: '시험 경첩', unit: '개', total: 7, change_pct: null },
    ],
    etc: { total: 4, unit: '개', names: ['시험 본드', '시험 실리콘'] },
    over_count: 2,
    pinned: [{ id: 1, name: '18T 시험판' }, { id: 2, name: '시험 엣지' }],
    families: [family, { ...family, name: '기타', per_sheet: {}, per_meter: null, over: 0 }, { ...family, over: 3 }, { ...family, over: null }],
    over: [heavy, { ...heavy, drawing_no: null, diff_pct: -5, customer: '<i>시험손님나</i>' }, { ...heavy, diff_pct: 0 }],
    models: [model, { ...model, pill_kind: 'add', pill: '', show_unit: true }, { ...model, pill_kind: 'etc', pill: '' }],
    ...values,
  };
}

const EMPTY = answer({ coverage: { total: 0, done: 0, pct: null }, kpis: [], etc: { total: 0, unit: '', names: [] }, over_count: 0, families: [], over: [], models: [] });

const WORDS = {
  입력률: 'Filled', 기타: 'Other', '{n}월': 'Month {n}', '{n}건': ['{n} order', '{n} orders'], 지난달보다: 'vs last month', 없음: 'None',
  '도면 {n}': 'Sheet {n}', '(도면 {total}장 중 {done}장)': '({done} of {total})', 붙박이장: 'Closet', 건: 'orders', '추가한 자재': 'Added',
};

it('이번 달 숫자를 받아 카드와 표 셋을 옛 화면과 똑같이 그린다', async () => {
  for (const script of [true, false]) {
    const visit = await stats(async (page) => {
      page.on(ROUTE, good(answer()));
      await page.open();
    }, { script });
    expect(visit.calls).toEqual([{
      method: 'GET', url: `${API}/stats?from=2026-12-01&to=2026-12-31&factory=0`, credentials: 'same-origin', headers: '{"Accept":"application/json"}', body: null,
    }]);
    expect(visit.last).toContain('(도면 1,200장 중 900장)');
    expect(visit.last).toContain('지난달보다 \u22123%');
    expect(visit.last).toContain('1,234.6');
  }
});

it('영어 화면에서는 글만 영어로 바꾸고 사람이 적은 글에는 옮기지 말라고 표시한다', async () => {
  const visit = await stats(async (page) => {
    page.on(ROUTE, good(answer()));
    await page.open();
  }, { words: WORDS });
  expect(visit.last).toContain('vs last month +12%');
  expect(visit.last).toContain('<a class="fms-link" translate="no"');
  expect(visit.last).toContain('Closet · Sheet 2');
  expect(visit.last).toContain('3 orders');
});

it('넣은 자재가 없는 기간이면 표마다 없다는 글이 나온다', async () => {
  for (const words of [null, WORDS]) {
    const visit = await stats(async (page) => {
      page.on(ROUTE, good(EMPTY));
      await page.open();
      page.on(ROUTE, good(answer({ over: [] })));
      await page.press('[data-fms-factory="1"]');
    }, { words });
    expect(visit.shots[1]).toContain('이 기간에 넣은 자재가 없어요.');
    expect(visit.shots[1]).toContain('\u2014');
    expect(visit.last).toContain('평소보다 많이 쓴 주문이 없어요.');
  }
});

it('기간과 공장을 고르면 그 조건으로 다시 받고 견주는 말도 바뀐다', async () => {
  const visit = await stats(async (page) => {
    page.on(ROUTE, good(answer()));
    await page.open();
    page.on(ROUTE, good(answer({ period: { kind: 'week', month: 12, label: '12/21~12/27' } })));
    await page.press('[data-fms-period="week"]');
    page.on(ROUTE, good(answer({ period: { kind: 'custom', month: 12, label: '12/1~12/24' } })));
    await page.press('[data-fms-period="custom"]');
    await page.press('[data-fms-factory="2"]');
    await page.change('#fmsFrom', '2026-12-10');
    await page.change('#fmsTo', '2026-12-05'); // 끝이 시작보다 앞이면 부르지 않는다
    await page.change('#fmsTo', '');
    await page.press('[data-fms-period="last"]');
    await page.press('[data-fms-period="custom"]');
    await page.change('#fmsTo', '2026-12-11');
    await page.press('.fms-gap');
  });
  expect(visit.calls.map((call) => call.url.split('?')[1])).toEqual([
    'from=2026-12-01&to=2026-12-31&factory=0', 'from=2026-12-21&to=2026-12-27&factory=0', 'from=2026-12-01&to=2026-12-24&factory=0',
    'from=2026-12-01&to=2026-12-24&factory=2', 'from=2026-12-10&to=2026-12-24&factory=2', 'from=2026-11-01&to=2026-11-30&factory=2',
    'from=2026-12-10&to=2026-12-11&factory=2',
  ]);
  expect(visit.shots[3]).toContain('지난주보다 +12%');
  expect(visit.shots[5]).toContain('지난 기간보다 +12%');
});

it('받지 못하면 다시 누르라고 알린다', async () => {
  const broken = { ...answer(), models: null };
  for (const reply of [offline, notJson, json({ success: false, data: null, error: '안 됨' }, 400), good(null), good(broken)]) {
    const visit = await stats(async (page) => {
      page.on(ROUTE, reply);
      await page.open();
    });
    expect(visit.last).toContain('불러오지 못했어요. 다시 눌러 주세요.');
  }
});

it('늦게 온 앞의 답은 나중에 고른 화면을 덮지 않는다', async () => {
  for (const late of [good(answer({ over_count: 777 })), offline]) {
    const visit = await stats(async (page) => {
      let send: () => void = () => undefined;
      page.on(ROUTE, (call) => new Promise((resolve) => { send = () => resolve(late(call)); }));
      await page.open();
      page.on(ROUTE, good(answer({ over_count: 55 })));
      await page.press('[data-fms-period="week"]');
      send();
      await page.shot();
    });
    expect(visit.last).toContain('55');
    expect(visit.last).not.toContain('777');
    expect(visit.last).not.toContain('불러오지 못했어요');
  }
});

it('화면이 적어 준 기간이 비었거나 깨졌으면 부르지 않는다', async () => {
  for (const broken of ['', '{깨짐', 'null', '{}']) {
    const visit = await stats(async (page) => {
      await page.open();
      await page.press('[data-fms-period="week"]');
      await page.press('[data-fms-period="custom"]');
    }, { attributes: { 'data-fms-presets': broken, 'data-fms-api': '' } });
    expect(visit.calls).toEqual([]);
  }
});
