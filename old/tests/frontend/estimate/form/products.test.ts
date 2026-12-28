/** 제품 목록 받기. 옛 화면과 새 화면에 같은 답을 주고 보낸 것 · 화면 · 남긴 기록을 견준다. */

import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { Product } from '../../../../frontend/estimate/base/types';
import type { StoredComponent } from '../../../../frontend/estimate/form/base-rows';
import { PRODUCTS } from '../twin/cases';
import { openNewPage, openOldPage, shape, type OldPage, type PageSetup } from '../twin/page';

const calculateEstimate = vi.hoisted(() => vi.fn());
vi.mock('../../../../frontend/estimate/money/show-current', () => ({ calculateEstimate }));

const LIST = '#baseComponentsContainer';

function withoutHidden(root: Element | null): string {
  return JSON.stringify(shape(root)).replace(/"style=display: ?none;?"/g, '"숨김"').replace(/"style=",?/g, '').replace(/,\]/g, ']');
}

/** 옛 화면에서는 제품 고르기 창이 저절로 켜져 칸마다 단추를 붙인다. 그것은 다른 모듈의 몫이라 걷어 낸다. */
function withoutPicker({ document: page }: OldPage): Element {
  page.querySelectorAll('.wd-cat-trigger').forEach((trigger) => trigger.remove());
  page.querySelectorAll('.wd-cat-src').forEach((select) => {
    select.classList.remove('wd-cat-src');
    select.removeAttribute('data-wd-cat-enhanced');
  });
  return page.body;
}

interface Case {
  setup: PageSetup;
  /** 목록이 오기 전에 화면에 있던 줄. */
  before?: StoredComponent[];
  /** 주면 이것으로 `fetch` 를 갈음한다. */
  fetch?: () => Promise<Response>;
  /** 구성품 상자가 없는 화면. */
  noContainer?: boolean;
}

/** 두 화면에서 목록을 받는다. 셈한 횟수와 남긴 오류는 저마다 센다. */
async function loadBoth({ setup, before, fetch, noContainer }: Case) {
  const errors = vi.spyOn(console, 'error').mockImplementation(() => {});
  const old = await openOldPage({ ...setup, still: true });
  const { WdCalculatorBaseComponentsUI: ui, WdCalculatorProductCatalogUI: catalog, WdCalculatorProductsState: held } = old.names;
  const oldCalculate = vi.fn();
  ui.configure({ getProducts: held.getProducts, getCalculateEstimate: () => oldCalculate });
  ui.initBaseComponentsLiveInteractions();
  catalog.configure({
    getProducts: held.getProducts, setProducts: held.setProducts,
    updateBaseProductSelectOptions: ui.updateBaseProductSelectOptions, ensureBaseComponentsUI: ui.ensureBaseComponentsUI,
  });
  if (noContainer) old.document.querySelector(LIST)!.remove();
  if (before) ui.ensureBaseComponentsUI(before);
  if (fetch) old.names.fetch = fetch;
  const oldGiven = await catalog.loadProducts();
  const oldErrors = errors.mock.calls.map(([text]) => text);
  errors.mockClear();

  const fresh = openNewPage(setup);
  const state = await import('../../../../frontend/estimate/state');
  const rows = await import('../../../../frontend/estimate/form/base-rows');
  const { loadProducts } = await import('../../../../frontend/estimate/form/products');
  rows.startBaseRows();
  if (noContainer) document.querySelector(LIST)!.remove();
  if (before) rows.ensureBaseRows(before);
  if (fetch) vi.stubGlobal('fetch', fetch);
  const given = await loadProducts();
  const freshErrors = errors.mock.calls.map(([text]) => text);

  expect(fresh.sent).toEqual(old.sent);
  expect(fresh.said).toEqual(old.said);
  expect(withoutHidden(fresh.document.body)).toBe(withoutHidden(withoutPicker(old)));
  expect(state.getProducts()).toEqual(JSON.parse(JSON.stringify(held.getProducts())));
  expect(calculateEstimate.mock.calls).toEqual(oldCalculate.mock.calls);
  expect(freshErrors).toEqual(oldErrors);
  return { given, oldGiven, fresh, errors: freshErrors, rows, calculated: calculateEstimate.mock.calls.length };
}

beforeEach(() => {
  vi.resetModules();
  calculateEstimate.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const products = PRODUCTS as Product[];

it('목록을 받아 담고, 줄이 없으면 빈 줄 하나를 만든다', async () => {
  const { given, oldGiven, fresh, rows, calculated } = await loadBoth({ setup: { products } });
  expect(given).toEqual(oldGiven);
  expect(given).toHaveLength(products.length);
  expect(fresh.sent).toEqual([{ method: 'GET', url: '/api/wdcalculator/products', body: null }]);
  expect(rows.readBaseRows()).toHaveLength(1);
  expect(calculated).toBe(0);
});

it('먼저 열어 둔 견적의 제품을 고르고 한 번만 다시 셈한다', async () => {
  const { rows, calculated } = await loadBoth({ setup: { products }, before: [{ productId: 9001, widthMm: 2400 }, { mode: 'manual', manualName: '주문 제작' }] });
  expect(rows.readBaseRows()).toMatchObject([{ productId: 9001 }, { manualName: '주문 제작' }]);
  expect(calculated).toBe(1);
});

it('구성품 상자가 없는 화면에서도 목록은 담는다', async () => {
  const { given } = await loadBoth({ setup: { products }, noContainer: true });
  expect(given).toHaveLength(products.length);
});

it.each([
  ['거절', 200, { success: false, error: '권한이 없습니다' }],
  ['서버 오류', 500, { success: false }],
  ['성공 표시 없음', 200, {}],
])('서버가 받아들이지 않으면 화면을 그대로 둔다: %s', async (_name, status, json) => {
  const { given, oldGiven, errors, rows } = await loadBoth({ setup: { answer: () => ({ status, json }) }, before: [{ productId: 9001 }] });
  expect([given, oldGiven, errors]).toEqual([null, null, []]);
  expect(rows.readBaseRows()).toMatchObject([{ productId: 9001 }]);
});

it('목록이 빠진 답은 빈 목록으로 본다', async () => {
  const { given, rows } = await loadBoth({ setup: { answer: () => ({ json: { success: true } }) } });
  expect(given).toEqual([]);
  expect(rows.readBaseRows()).toHaveLength(1);
});

it.each([
  ['연결이 끊김', () => Promise.reject(new TypeError('끊김'))],
  ['JSON 이 아닌 답', () => Promise.resolve(new Response('<html>점검</html>'))],
  ['비어 있는 답', () => Promise.resolve(new Response('null'))],
])('받지 못하면 까닭을 기록하고 null 을 돌려준다: %s', async (_name, fetch) => {
  const { given, oldGiven, errors } = await loadBoth({ setup: {}, fetch });
  expect([given, oldGiven, errors]).toEqual([null, null, ['Error loading products:']]);
});
