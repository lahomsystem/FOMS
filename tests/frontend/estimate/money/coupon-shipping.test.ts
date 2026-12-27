/** 쿠폰 · 배송비 · 금액 칸을 옛 화면과 새 화면에서 똑같이 고치고, 쉼표 · 커서 자리 · 다시 셈한 때와 횟수를 견준다. */

import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { BaseComponent, EstimateItem, Product } from '../../../../frontend/estimate/base/types';
import { PRODUCTS } from '../twin/cases';
import { openNewPage, openOldPage, shape, type, type OldPage, type Page } from '../twin/page';

const read = vi.hoisted(() => ({ bases: vi.fn<() => BaseComponent[]>() }));
vi.mock('../../../../frontend/estimate/form/base-rows', () => ({ readBaseRows: read.bases }));
vi.mock('../../../../frontend/estimate/form/option-rows', () => ({ readOptionRows: () => [] }));
vi.mock('../../../../frontend/estimate/form/notes', () => ({ collectNotes: () => '' }));

const products = PRODUCTS.filter((one): one is Product => Boolean(one));
const dress: BaseComponent = { mode: 'select', productId: 9005, widthInput: '2400' };
/** 셈할 때마다 알림이 하나 뜨므로 알림 수가 곧 셈한 횟수다. */
const unreadable: BaseComponent = { ...dress, widthInput: '가로 모름' };
const kept: EstimateItem[] = [{ id: 'est_1', productName: '옷방', widthMm: 0, basePrice: 500000, additionalPrice: 0, options: [] }];

let old: OldPage;
let fresh: Page;
let undo: (() => void)[];

beforeEach(async () => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  for (const level of ['log', 'warn', 'error'] as const) vi.spyOn(console, level).mockImplementation(() => undefined);
  old = await openOldPage({ products });
  fresh = openNewPage({ products });
  undo = [];
  const listenOn = document.addEventListener.bind(document);
  // 문서는 시험끼리 함께 쓰므로 단 듣기를 시험이 끝날 때 떼어 낸다.
  vi.spyOn(document, 'addEventListener').mockImplementation((name: string, run: any, options?: any) => {
    listenOn(name, run, options);
    undo.push(() => document.removeEventListener(name, run, options));
  });
  vi.resetModules();
});

afterEach(() => {
  undo.forEach((stop) => stop());
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

/** 옛 화면에 줄과 담아 둔 견적을 넣고, 같은 화면에서 새 모듈을 켠다. */
async function start(components: BaseComponent[], estimates: EstimateItem[], without: string[] = []) {
  const { names } = old;
  names.WdCalculatorBaseComponentsUI.ensureBaseComponentsUI(components);
  names.WdCalculatorEstimatesState.setEstimates(JSON.parse(JSON.stringify(estimates)));
  names.WdCalculatorRenderEstimatesList.renderEstimatesList();
  read.bases.mockImplementation(() => JSON.parse(JSON.stringify(names.WdCalculatorBaseComponentsUI.readBaseComponentsFromUI())));
  fresh.document.body.innerHTML = old.document.body.innerHTML;
  for (const selector of without) fresh.document.querySelector(selector)!.remove();
  const state = await import('../../../../frontend/estimate/state');
  state.setProducts(products);
  state.setEstimates(estimates);
  const amounts = await import('../../../../frontend/estimate/money/amount-input');
  const { startCouponAndShipping } = await import('../../../../frontend/estimate/money/coupon-shipping');
  amounts.startAmountInputs();
  startCouponAndShipping();
  for (const page of [old, fresh]) page.said.length = 0;
}

const seen = (page: Page) => ({
  said: [...page.said],
  screen: ['#baseEstimateSection', '.col-lg-5', '#totalEstimatesSummary', '#globalCouponValue', '#shippingCost'].map((part) =>
    shape(page.document.querySelector(part))),
});

const STEPS: [string, string, string[]][] = [
  ['#globalCouponValue', '50000', ['input']], ['#globalCouponValue', '60000', ['change']], ['#globalCouponValue', '70000', ['blur']],
  ['#globalCouponValue', '0', ['input', 'change']], ['#globalCouponValue', '', ['input', 'change', 'blur']],
  ['#shippingCost', '30000', ['input']], ['#shippingCost', '1234567', ['change']], ['#shippingCost', '', ['input', 'change']],
];

it.each([
  ['담아 둔 견적이 있음', [dress], kept], ['담아 둔 견적이 없음', [dress], []],
  ['셈할 때마다 알림이 뜸', [unreadable], kept], ['셈할 때마다 알림이 뜨고 담아 둔 견적도 없음', [unreadable], []],
] as [string, BaseComponent[], EstimateItem[]][])('고친 뒤 같은 때에 같은 횟수로 다시 셈한다: %s', async (_, components, estimates) => {
  await start(components, estimates);
  for (const wait of [499, 1]) {
    vi.advanceTimersByTime(wait);
    expect(seen(fresh)).toEqual(seen(old));
  }
  for (const [selector, value, events] of STEPS) {
    for (const page of [old, fresh]) type(page, selector, value, events);
    for (const wait of [0, 99, 1]) {
      vi.advanceTimersByTime(wait);
      expect(seen(fresh), `${selector} ${value} ${wait}`).toEqual(seen(old));
    }
  }
});

it('배송비 포함을 끄고 켜면 바로 다시 셈한다', async () => {
  await start([dress], kept);
  for (const page of [old, fresh]) type(page, '#shippingCost', '30000');
  const final = () => fresh.document.querySelector('#totalAllFinalPrice')!.textContent;
  expect(final()).toBe('519,000원');
  for (const page of [old, fresh]) page.document.querySelector<HTMLInputElement>('#shippingIncluded')!.click();
  expect(final()).toBe('489,000원');
  expect(seen(fresh)).toEqual(seen(old));
});

it('화면을 열고 0.5초 뒤 한 번, 쿠폰을 적고 0.1초 뒤 한 번만 셈한다', async () => {
  await start([unreadable], []);
  vi.advanceTimersByTime(500);
  for (const page of [old, fresh]) expect(page.said).toHaveLength(1);
  for (const page of [old, fresh]) type(page, '#globalCouponValue', '5000', ['input']);
  vi.advanceTimersByTime(100);
  for (const page of [old, fresh]) expect(page.said).toHaveLength(2);
});

it('쿠폰 칸이 없으면 기록만 남기고 배송비는 그대로 듣는다', async () => {
  await start([dress], kept, ['#globalCouponValue']);
  expect(console.error).toHaveBeenCalledWith('쿠폰 입력 필드를 찾을 수 없습니다!');
  type(fresh, '#shippingCost', '30000');
  expect(fresh.document.querySelector('#totalAllFinalPrice')!.textContent).toBe('519,000원');
});

const FIELDS = [
  '<input class="base-manual-price30">', '<input class="base-manual-price1m">', '<input class="base-additional-fee-amount">',
  '<input data-option-price>', '<input class="wdc2-dinput">', '<input class="wdc2-oamt">', '<input class="wdc2-subfee__amt">',
  '<input class="wdc2-directcell__amt">', '<input class="wdc2-psheet__in" inputmode="numeric">', '<input class="wdc2-psheet__in">',
  '<input class="base-width-input">', '<input class="wdc2-win">', '<input class="base-manual-price1">', '<input data-option-quantity>',
  '<textarea class="base-width-input"></textarea>',
];
const WRITTEN = ['', '1', '123', '1234', '12345', '1,2345', '1,234', '12,34', '1234,567', '-', '-5000', '만원', '5만원', '0', '007', '1.5', '１２', ' 1200 '];

/** 한 칸에 글과 커서를 두고 적었다고 알린 뒤, 남은 글과 커서를 본다. */
function typed(page: Page, field: string, value: string, caret: number, isComposing = false): unknown {
  page.document.body.insertAdjacentHTML('beforeend', `<div id="tried">${field}</div>`);
  const box = page.document.querySelector('#tried')!;
  const input = box.firstElementChild as HTMLInputElement;
  input.value = value;
  input.setSelectionRange(caret, caret);
  input.dispatchEvent(new (page.window as any).InputEvent('input', { bubbles: true, isComposing }));
  const after = [input.value, input.selectionStart, input.selectionEnd];
  box.remove();
  return after;
}

it('나중에 생긴 금액 칸에도 쉼표를 넣고 커서를 같은 자리에 둔다', async () => {
  await start([dress], []);
  for (const field of FIELDS) {
    for (const value of WRITTEN) {
      for (let caret = 0; caret <= value.length; caret += 1) {
        expect(typed(fresh, field, value, caret), `${field} ${value} ${caret}`).toEqual(typed(old, field, value, caret));
      }
    }
  }
  expect(typed(fresh, FIELDS[0]!, '1234567', 4)).toEqual(['1,234,567', 6, 6]);
  expect(typed(fresh, '<input class="base-width-input">', '1200800', 7)).toEqual(['1200800', 7, 7]);
});

it('한글을 조합하는 중에는 건드리지 않는다', async () => {
  await start([dress], []);
  for (const page of [old, fresh]) expect(typed(page, FIELDS[0]!, '1234ㅁ', 5, true)).toEqual(['1234ㅁ', 5, 5]);
  for (const page of [old, fresh]) expect(typed(page, FIELDS[0]!, '1234마', 5)).toEqual(['1,234', 5, 5]);
});

it('따로 부르는 쉼표 넣기도 같고, 커서를 알려 주지 않는 칸에서 멈추지 않는다', async () => {
  const { formatAmountInput } = await import('../../../../frontend/estimate/money/amount-input');
  for (const kind of ['text', 'number']) {
    const results = [old, fresh].map((page) => {
      const input = page.document.createElement('input');
      input.type = kind;
      input.value = '98765';
      if (page === old) old.names.wdcFormatAmountInput(input);
      else formatAmountInput(input);
      return input.value;
    });
    expect(results[1], kind).toBe(results[0]);
  }
});
