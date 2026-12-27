import { expect, it } from 'vitest';
import { PRODUCTS } from './cases';
import { click, openNewPage, openOldPage, settle, shape, type } from './page';
import type { Product } from '../../../../frontend/estimate/base/types';

const products = PRODUCTS.filter((one): one is Product => Boolean(one));

it('옛 화면이 통째로 켜져 제품을 고르면 금액이 나오고, 견적을 더해 저장까지 한다', async () => {
  const old = await openOldPage({ products });
  type(old, '#customerName', '홍길동');
  const id = String(products.find((one) => one.name === '시험 옷방')!.id);
  type(old, '.base-product-select', id);
  type(old, '.base-width-input', '2,400');
  await settle();
  expect(old.document.querySelector('#finalPrice')!.textContent).toMatch(/[1-9][\d,]+원/);
  click(old, '#addEstimateBtn');
  await settle();
  expect(old.document.querySelector('#estimatesListContainer')!.textContent).toContain('시험 옷방');
  click(old, '#saveEstimateBtn');
  await settle();
  console.info(old.sent, old.said);
  expect(old.sent.some((one) => one.method === 'POST')).toBe(true);
});

it('새 모듈을 켤 화면의 처음 모양이 옛 화면과 같다', async () => {
  const old = await openOldPage({ still: true });
  const fresh = openNewPage();
  expect(shape(fresh.document.body)).toEqual(shape(old.document.body));
});
