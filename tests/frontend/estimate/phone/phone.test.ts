/** 휴대폰 화면. 옛 화면과 새 화면에 같은 손놀림을 하고 화면 전체를 견준다. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { Product } from '../../../../frontend/estimate/base/types';
import { PRODUCTS } from '../twin/cases';
import { click, openNewPage, openOldPage, type Page, type PageSetup, settle, shape, type } from '../twin/page';

const products = PRODUCTS.filter((one): one is Product => Boolean(one));
const closet = String(products.find((one) => one.name === '시험 옷방')!.id);
const perMeter = String(products.find((one) => one.pricing_type === '1m')!.id);
const SAVED = [{ id: 11, customer_name: '홍길동', created_at: '2026-12-01T03:00:00', estimate_data: { estimates: [{ id: 'est_1', productId: Number(closet), productName: '시험 옷방', widthMm: 2400, basePrice: 100, totalPrice: 100, options: [] }], totalPrice: 100 } }];
const NOTES = [{ name: '설치', options: [{ name: '엘리베이터 없음' }] }];
const OPTIONS = [{ name: '화장대', options: [{ name: '화장대A', price: 150000 }] }];

async function wait(ms: number): Promise<void> {
  for (let left = ms; left > 0; left -= 50) {
    vi.advanceTimersByTime(50);
    await settle(1);
  }
  await settle();
}

const narrow = (page: Page): void => (page.window as any).happyDOM.setViewport({ width: 390, height: 844 });

async function openPair(more: PageSetup = {}): Promise<{ old: Page; fresh: Page }> {
  const setup: PageSetup = {
    products, categories: OPTIONS, notesCategories: NOTES, after: ['mobile-enhance'],
    answer: ({ url }) => (url.includes('search-estimates') ? { json: { success: true, estimates: SAVED } } : null), ...more,
  };
  const old = await openOldPage(setup);
  const fresh = openNewPage(setup);
  const from = '../../../../frontend/estimate';
  const start = async (file: string, ...names: string[]): Promise<void> => {
    const module = await import(`${from}/${file}`);
    for (const name of names) void module[name]();
  };
  await start('money/amount-input', 'startAmountInputs');
  await start('picker/category', 'startCategoryPicker');
  await start('picker/multi-add', 'startMultiAdd');
  await start('form/base-rows', 'startBaseRows');
  await start('form/option-rows', 'startAddOptionButton');
  await start('money/coupon-shipping', 'startCouponAndShipping');
  await start('form/notes', 'startNotes');
  await start('form/products', 'loadProducts');
  await start('list/add', 'startAddButton');
  await start('list/events', 'startListEvents');
  await start('saved/save', 'startSaveButton');
  await start('saved/sidebar', 'startSidebar');
  await start('saved/from-url', 'startFromUrl');
  await start('form/base-rows', 'ensureBaseRows');
  await start('phone/phone', 'startPhone');
  await wait(600);
  return { old, fresh };
}

/** 정해진 모양은 새 화면에서 클래스로 준다. 때마다 다른 번호는 지운다. */
function look(page: Page): string[] {
  const text = JSON.stringify(shape(page.document.body), null, 1)
    .replace(/data-option-id=[^"]+/g, 'data-option-id=').replace(/est_\d+_\w+/g, 'est_새것').replace(/ (invisible|text-nowrap)/g, '');
  return [...text.split('\n').filter((line) => !/^ *("style=.*|"attributes": \[|\],?|"data-(categories|notes-categories)=.*)$/.test(line)).map((line) => line.replace(/,$/, '')), ...page.said];
}

async function both({ old, fresh }: { old: Page; fresh: Page }, act: (page: Page) => void, ms = 700): Promise<void> {
  act(old);
  act(fresh);
  await wait(ms);
  expect(look(fresh)).toEqual(look(old));
}

function press(page: Page, selector: string, index = 0): void {
  const target = page.document.querySelectorAll<HTMLElement>(selector)[index];
  if (!target) throw new Error(`${selector} ${index}번째가 없습니다`);
  target.click();
}

function say(page: Page, selector: string, name: string, key = ''): void {
  const event = new (page.window as any).Event(name, { bubbles: true, cancelable: true });
  Object.assign(event, { key });
  page.document.querySelector(selector)!.dispatchEvent(event);
}

beforeEach(() => {
  vi.resetModules();
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
});
afterEach(() => {
  (window as any).happyDOM.setViewport({ width: 1024, height: 768 });
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it('넓은 화면에서는 그대로 두고, 좁아지면 갈아입고, 다시 넓어져도 되돌리지 않는다', async () => {
  const pair = await openPair();
  await both(pair, () => {});
  expect(pair.fresh.document.querySelector('.wd-mhead')).toBeNull();
  await both(pair, narrow);
  expect(pair.fresh.document.querySelector('.wd-mhead')).not.toBeNull();
  await both(pair, (page) => (page.window as any).happyDOM.setViewport({ width: 1200, height: 800 }));
  await both(pair, narrow);
});

it('구성품 줄: 고르고 · 방식을 바꾸고 · 더하고 · 접었다 편다', async () => {
  const pair = await openPair();
  await both(pair, narrow);
  await both(pair, (page) => type(page, '.base-product-select', closet));
  await both(pair, (page) => type(page, '.base-width-input', '1200+1200'));
  await both(pair, (page) => type(page, '.base-width-input', '가나다'));
  await both(pair, (page) => type(page, '.base-product-select', perMeter));
  await both(pair, (page) => type(page, '.base-width-input', '2400'));
  await both(pair, (page) => click(page, '.wd-bc-summary'));
  await both(pair, (page) => click(page, '#addBaseComponentBtn'));
  await both(pair, (page) => press(page, '.base-mode-btn[data-mode="manual"]', 1));
  await both(pair, (page) => press(page, '.wd-bc-summary', 1));
  await both(pair, (page) => {
    type(page, '.base-component-row:nth-child(2) .base-manual-price30', '187000');
    type(page, '.base-component-row:nth-child(2) .base-width-input', '900');
  });
  await both(pair, (page) => type(page, '.base-component-row:nth-child(2) .base-manual-pricing-type', '1m'));
  await both(pair, (page) => type(page, '.base-component-row:nth-child(2) .base-manual-price1m', '330000'));
  await both(pair, (page) => type(page, '.base-component-row:nth-child(2) .base-manual-name', '현장 "맞춤"'));
  await both(pair, (page) => press(page, '.base-mode-btn[data-mode="direct"]', 1));
  await both(pair, (page) => press(page, '.base-add-fee-btn', 1));
  await both(pair, (page) => {
    type(page, '.base-additional-fee-name', '<b>사다리차</b>');
    type(page, '.base-additional-fee-amount', '120000');
  });
  await both(pair, (page) => press(page, '.base-remove-btn', 0));
});

it('옵션과 비고: 불러오기와 직접을 바꾸고, 비고를 편다', async () => {
  const pair = await openPair();
  await both(pair, narrow);
  await both(pair, (page) => click(page, '#addOptionBtn'));
  await both(pair, (page) => click(page, '.wd-multi-overlay [class*="direct"], .wd-multi-overlay button'));
  await both(pair, (page) => press(page, '#notesContainer .wd-seg__btn', 1));
  await both(pair, (page) => type(page, '.note-input', '계단 있음'));
  await both(pair, (page) => press(page, '#notesContainer .wd-seg__btn', 1));
  await both(pair, (page) => press(page, '#notesContainer .wd-seg__btn', 0));
  await both(pair, (page) => click(page, '.wd-esec--collapsible .wd-esec__head'));
  await both(pair, (page) => say(page, '.wd-esec--collapsible .wd-esec__head', 'keydown', 'Enter'));
  await both(pair, (page) => say(page, '.wd-esec--collapsible .wd-esec__head', 'keydown', 'a'));
});

it('고르기 칸을 누르면 아래에서 창이 올라온다', async () => {
  const pair = await openPair();
  await both(pair, narrow);
  await both(pair, (page) => say(page, '.base-mode-select', 'mousedown'));
  await both(pair, (page) => say(page, '.base-product-select', 'mousedown'));
  await both(pair, (page) => press(page, '.wd-selsheet__opt', 3));
  await both(pair, (page) => say(page, '.base-product-select', 'keydown', 'Enter'));
  await both(pair, (page) => press(page, '.wd-selsheet__opt', 3));
  await both(pair, (page) => say(page, '.note-select', 'mousedown'));
  await both(pair, (page) => click(page, '[data-wd-selclose]'));
  await both(pair, (page) => say(page, '.note-select', 'keydown', ' '));
  await both(pair, (page) => click(page, '.wd-selsheet-backdrop'));
});

it.each([true, false])('담은 견적을 고친다(물음에 %j)', async (confirm) => {
  const pair = await openPair({ confirm });
  await both(pair, narrow);
  const write = (page: Page, width: string): void => {
    type(page, '#customerName', '홍길동');
    type(page, '.base-product-select', closet);
    type(page, '.base-width-input', width);
  };
  await both(pair, (page) => click(page, '[data-wd-new]'));
  await both(pair, (page) => write(page, '2400'));
  await both(pair, (page) => click(page, '[data-wd-edone]'));
  await both(pair, (page) => click(page, '[data-wd-new]'));
  await both(pair, (page) => write(page, '1200'));
  await both(pair, (page) => click(page, '[data-wd-edone]'));
  await both(pair, (page) => press(page, '.card[data-estimate-id] .card-body', 1));
  await both(pair, (page) => press(page, '.card[data-estimate-id] .card-body', 0));
  await both(pair, (page) => type(page, '.base-width-input', '3000'));
  await both(pair, (page) => click(page, '[data-wd-edone]'));
  await both(pair, (page) => press(page, '.card[data-estimate-id] .card-body', 0));
  await both(pair, (page) => click(page, '[data-wd-eclose]'));
  await both(pair, (page) => press(page, '.delete-estimate-btn[data-estimate-id]', 0));
  await both(pair, (page) => click(page, '[data-wd-save]'), 4000);
});

it.each([true, false])('저장된 견적 창에서 불러온다(물음에 %j)', async (confirm) => {
  const pair = await openPair({ confirm });
  await both(pair, narrow);
  await both(pair, (page) => click(page, '[data-wd-saved]'));
  await both(pair, (page) => click(page, '[data-wd-close]'));
  await both(pair, (page) => click(page, '[data-wd-saved]'));
  await both(pair, (page) => click(page, '.wd-msheet-backdrop'));
  await both(pair, (page) => click(page, '[data-wd-saved]'));
  await both(pair, (page) => click(page, '.load-estimate-btn'));
  expect(pair.fresh.document.querySelector<HTMLElement>('.wd-msheet')!.hidden).toBe(confirm);
});
