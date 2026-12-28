/** 제품별 탭 시험이 함께 쓰는 화면과 자료. 이름과 금액은 모두 지어낸 것이다. */

import { BRAND_KEY } from '../../../frontend/settlement/products/model';
import type { ProductsData } from '../../../frontend/settlement/products/model';
import { setUpProducts } from '../../../frontend/settlement/products/tab';
import template from '../../../templates/settlement/products.html?raw';
import { need, openShell, settled } from '../support/screen';
import { json, startServer } from '../support/server';
import type { Server } from '../support/server';

export const PRODUCTS = 'GET /api/settlement/products';
export const BRAND = '시험브랜드';
export const OTHER = '시험일반';

type Period = NonNullable<ProductsData['period']>;

/** 예상과 실제가 같은 제품군 하나. 채널을 나누지 않으면 모두 일반 매출로 본다. */
export function sales(amount: number, orders = 1, brand = 0, naver = 0): Period[string] {
  const both = (value: number) => ({ expected: value, actual: value });
  return {
    ...both(amount), expected_orders: orders, actual_orders: orders, expected_items: orders, actual_items: orders,
    general: both(amount - brand), [BRAND_KEY]: both(brand), naver: both(naver),
  };
}

export function productsReply(period: Period, series: NonNullable<ProductsData['series']> = []) {
  const families = Object.keys(period).map((code) => ({ code, label: `시험제품 ${code}` }));
  return json({ success: true, data: { families, series, period } });
}

interface Options { tab?: string; range?: string; period?: Period; series?: ProductsData['series'] }

export async function openProducts(options: Options = {}): Promise<{ shell: HTMLElement; server: Server }> {
  const { tab = 'products', range = '2026-03-01..2026-03-31', period = { A: sales(1000) }, series } = options;
  const server = startServer();
  server.on(PRODUCTS, () => productsReply(period, series));
  const shell = openShell(template, { tab, range });
  const { dataset } = need(shell, '[data-foms-settlement-products]');
  dataset.brandLabel = BRAND;
  dataset.otherLabel = OTHER;
  setUpProducts(shell);
  await settled();
  return { shell, server };
}
