/** 오래전에 저장한 견적의 카드와 입력 칸, 늦게 온 제품 목록, 입력 칸 비우기를 옛 화면과 견준다. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { Product } from '../../../../frontend/estimate/base/types';
import { type } from '../twin/page';
import { dropListeners, openPair, press } from './pair';

vi.mock('../../../../frontend/estimate/picker/multi-add', () => ({ openNotePicker: () => false, openOptionPicker: () => false }));

const STORED = [
  { id: 11, productId: 1, productName: '하나짜리', widthMm: 2400, basePrice: 816000, totalPrice: 816000 },
  { id: 12, productId: '2', productName: '<b>글 번호</b>', widthMm: '1800', basePrice: '500000', additionalPrice: '3', totalPrice: null },
  { id: 13, productName: '제품 없음', widthMm: null, displayName: '직접 지은 "이름"', basePrice: 'x' },
  {
    id: '14', productName: '복합 기본', displayName: '복합 기본 (3건)', basePrice: 1234567.8, additionalPrice: 90000, totalPrice: 1324567.8,
    baseComponents: [{ mode: 'select', productId: 1, widthMm: 900 }, { mode: 'direct', widthMm: 0, additionalFees: [{ name: '코너', amount: 45000 }] },
      { mode: 'manual', widthMm: 1000, widthInput: '500+500', manualName: '주문', manualPricing: { pricing_type: '1m', price_1m: 200000 } }],
    options: [{ name: '서랍 > 3단', price: 45000, quantity: 2 }, { name: '직접 <적음>', price: '1000', quantity: '3' }, { name: '값 없음' }, { price: 5, quantity: 0 }],
    notes: ' 설치 > 사다리차 \n\n 현관 "좁음" ',
  },
  { id: 15, productName: '빈 비고', widthMm: 1, basePrice: 0, notes: '  ', baseComponents: [] },
];

beforeEach(() => {
  for (const level of ['log', 'error'] as const) vi.spyOn(console, level).mockImplementation(() => undefined);
});
afterEach(() => {
  dropListeners();
  vi.useRealTimers();
  window.localStorage.clear();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it('저장된 견적마다 카드와 입력 칸이 같고, 그대로 되돌려 넣은 값도 같다', async () => {
  const { both, open, fresh } = await openPair();
  await open(STORED, { coupon_discount: 5000, shipping_cost: 30000, notes: '묶음의 비고' });
  expect(fresh.document.querySelectorAll('.card[data-estimate-id]')).toHaveLength(STORED.length);
  for (let i = 0; i < STORED.length; i += 1) {
    await both((page) => press(page, '.edit-estimate-btn', i));
    await both((page) => press(page, '#addEstimateBtn'));
  }
  await both((page) => press(page, '.copy-estimate-btn', 1));
});

it('구성품을 나누기 전에 직접 적은 단가도 되살린다', async () => {
  const { both, old, state } = await openPair();
  const made = () => ({ id: 'm1', productName: '옛 직접', widthMm: 1500, basePrice: 1, manualPricing: { pricing_type: '30cm', price_30cm: 60000, price_1cm: 2000 } });
  old.names.WdCalculatorEstimatesState.setEstimates([made()]);
  old.names.WdCalculatorRenderEstimatesList.renderEstimatesList();
  state.setEstimates([made()]);
  (await import('../../../../frontend/estimate/list/render')).renderEstimatesList();
  await both((page) => press(page, '.edit-estimate-btn'));
  expect(document.querySelector('.base-manual-price30')).toMatchObject({ value: '60,000' });
});

it('제품 목록이 카드보다 늦게 오면 단가 줄을 채운다', async () => {
  const { both, open, old, state, fresh } = await openPair({ products: [] });
  await open(STORED);
  const unit = () => fresh.document.querySelector('.wd-estimate-unit-meta')!.textContent;
  expect(unit()).toBe('단가 정보 없음');
  const late: Product[] = [{ id: 1, name: '시험 슬라이딩', pricing_type: '30cm', price_30cm: 102000, price_1cm: 3400 }];
  await both((page) => (page === old ? old.names.WdCalculatorProductsState : state).setProducts(late));
  expect(unit()).toBe('30cm 102,000원 / 1cm 3,400원');
});

it('단가를 보이지 않기로 한 브라우저에서는 단가 줄이 없다', async () => {
  const pair = await openPair();
  for (const page of [pair.old, pair.fresh]) page.window.localStorage.setItem('foms.wdcalculator.unitPriceMetaVisible', '0');
  await pair.open(STORED);
  expect(pair.fresh.document.querySelector('.wd-estimate-unit-meta')).toBeNull();
});

it('카드 한 장만 다시 그린다', async () => {
  const pair = await openPair();
  await pair.open(STORED);
  const { refreshEstimateCard, renderEstimatesList } = await import('../../../../frontend/estimate/list/render');
  const others = document.querySelector('[data-estimate-id="12"]');
  for (const list of [pair.old.names.WdCalculatorEstimatesState.getEstimates(), pair.state.getEstimates()]) Object.assign(list[0], { basePrice: 7, totalPrice: 7, notes: '새 비고' });
  await pair.both((page) => (page === pair.old ? pair.old.names.WdCalculatorRenderEstimatesList : { refreshEstimateCard }).refreshEstimateCard('11'));
  await pair.both((page) => (page === pair.old ? pair.old.names.WdCalculatorRenderEstimatesList : { refreshEstimateCard }).refreshEstimateCard('없는 번호'));
  expect(document.querySelector('[data-estimate-id="11"] .estimate-total-price')!.textContent).toBe('7원');
  expect(document.querySelector('[data-estimate-id="12"]')).toBe(others);
  const marked = () => Array.from(document.querySelectorAll('.quote-redrawn'), (body) => body.closest<HTMLElement>('.card')!.dataset.estimateId);
  expect(marked()).toEqual(['11']);
  await pair.both((page) => (page === pair.old ? pair.old.names.WdCalculatorRenderEstimatesList.renderEstimatesList() : renderEstimatesList()));
  expect(marked()).toEqual([]);
});

it.each([[0], [2]])('입력 칸을 비운다. 담긴 견적 %i개', async (count) => {
  const pair = await openPair();
  const { both } = pair;
  const reset = await import('../../../../frontend/estimate/list/reset-form');
  const { resetInputFormKeepCustomerName, resetInputFormToNewEstimate } = pair.old.names.WdCalculatorResetInputFormKeepCustomer;
  await pair.open(STORED.slice(0, count), { coupon_discount: 5000, shipping_cost: 30000, shipping_included: false });
  const fill = async () => {
    if (count) await both((page) => press(page, '.edit-estimate-btn'));
    await both((page) => type(page, '#customerName', ' 이영희 '));
    await both((page) => type(page, '.base-product-select', '1'));
    await both((page) => type(page, '.base-width-input', '1200'));
    await both((page) => press(page, '#addOptionBtn'));
    await both((page) => type(page, '[data-category-option-select]', '서랍|3단|45000'));
    await both((page) => type(page, '.note-select', '설치 > 사다리차'));
  };
  await fill();
  await both((page) => (page === pair.old ? resetInputFormKeepCustomerName() : reset.resetFormKeepCustomer()));
  await fill();
  await both((page) => (page === pair.old ? resetInputFormToNewEstimate() : reset.resetFormToNew()));
  expect(document.querySelector('#globalCouponValue')).toMatchObject({ value: '11000' });
  expect(document.querySelector('#currentQuoteUnitPriceMeta')!.textContent).toBe('');
});
