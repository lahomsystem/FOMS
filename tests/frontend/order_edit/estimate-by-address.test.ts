// @vitest-environment happy-dom
/** 주소로 연 견적서(태블릿 실측 양식의 견적 탭)는 들여다보기만 해서는 주문을 저장하지 않는다. */
import { afterEach, expect, it } from 'vitest';
import { el, put } from './e3-8-both';
import { type Desk, type World, each, page, same } from './e7b-both';

const ADDRESS = '/edit/7?open=erp-estimate&embedded=1&return_to=erp_measurement_dashboard';
const saved = { success: true, mutation_version: 3, structured_data: { parties: { customer: { name: '이영희' } }, items: [] } };
const world = (more: World = {}) => () => ({ sheets: [{ success: true, data: { customer_name: '이영희' } }], answers: { '/structured': [saved] }, ...more });
const saves = (asked: unknown[]) => asked.filter((one) => /structured","(PUT|POST|PATCH)/.test(JSON.stringify(one))).length;
const sheets = (asked: unknown[]) => asked.filter((one) => JSON.stringify(one).includes('/estimate-preview')).length;
const showTab = async (desk: Desk, ms = 3000) => { el('#erp-estimate-tab').dispatchEvent(new Event('shown.bs.tab')); await desk.settle(ms); };
const nameCustomer = () => { el('#erp-customer-name').value = '이영희'; };

afterEach(() => { window.history.replaceState(null, '', '/'); });

it('손님 이름을 채우기 전에 열리는 평소에는 옛 화면도 저장하지 않는다', async () => {
  window.history.replaceState(null, '', ADDRESS);
  for (const embedded of [true, false]) {
    const result = await same(page(), async (desk) => { await showTab(desk); desk.shot('엶'); nameCustomer(); await desk.settle(); }, world({ embedded }));
    expect(saves(result.asked)).toBe(0);
    expect(sheets(result.asked)).toBeGreaterThan(0);
  }
});

it('값이 먼저 채워져도 저장하지 않는다. 옛 화면은 스크립트가 늦게 오면 저장했다', async () => {
  window.history.replaceState(null, '', ADDRESS);
  const { before, after } = await each(page(), async (desk) => { nameCustomer(); await showTab(desk); }, world({ embedded: true }));
  expect(saves(before.asked)).toBe(1);
  expect(saves(after.asked)).toBe(0);
  expect(sheets(after.asked)).toBeGreaterThan(0);
});

it('주소로 열었어도 주문서를 고친 뒤에 다시 열면 먼저 저장한다', async () => {
  window.history.replaceState(null, '', ADDRESS);
  const result = await same(page(), async (desk) => { await showTab(desk); nameCustomer(); put('#erp-field', '2'); await showTab(desk); }, world());
  expect(saves(result.asked)).toBeGreaterThan(0);
});

it('탭을 손으로 처음 열 때는 고친 것이 없어도 전처럼 먼저 저장한다', async () => {
  for (const address of ['/edit/7', '/edit/7?open=erp-order']) {
    window.history.replaceState(null, '', address);
    const result = await same(page(), async (desk) => { nameCustomer(); await showTab(desk); }, world());
    expect(saves(result.asked)).toBeGreaterThan(0);
  }
});
