/** 저장된 견적: 목록 · 불러오기 · 지우기 · 주문과 잇기 · 저장 · 주소로 열기. 옛 화면과 같은 일을 시켜 견준다. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { Product } from '../../../../frontend/estimate/base/types';
import { PRODUCTS } from '../twin/cases';
import { type Answer, click, openNewPage, openOldPage, type Page, type PageSetup, type Sent, settle, shape, type } from '../twin/page';

const products = PRODUCTS.filter((one): one is Product => Boolean(one));
const closet = products.find((one) => one.name === '시험 옷방')!;
const item = {
  id: 'est_1', productId: closet.id, productName: closet.name, displayName: '안방 옷방', widthMm: 2400, basePrice: 1000000,
  options: [{ name: '화장대', price: 50000, quantity: 2 }], additionalPrice: 100000, totalPrice: 1100000,
  baseComponents: [{ mode: 'select', productId: closet.id, widthMm: 2400, widthInput: '2,400' }], notes: '',
};
const SAVED = [
  { id: 11, customer_name: '홍길동 "<b>"', created_at: '2026-12-01T03:00:00', estimate_data: { estimates: [item, { ...item, id: null, displayName: '', notes: '따로' }], totalPrice: 2200000, coupon_discount: 11000, shipping_cost: 30000, shipping_included: true, notes: '묶음 비고' } },
  { id: 12, customer_name: null, created_at: null, estimate_data: { estimates: [{ product: { name: '옛 제품' } }], totalPrice: 5000, coupon_discount: 11000, shipping_cost: 7000, shipping_included: false } },
  { id: 13, customer_name: '김철수', created_at: '2026-11-01T03:00:00', estimate_data: { estimates: [] } },
  { id: 14, customer_name: '이영희', created_at: '2026-11-01T03:00:00', estimate_data: null },
  { id: 15, customer_name: '이영희', created_at: '2026-11-01T03:00:00', estimate_data: { estimates: [{}] } },
];
const ORDERS = [1, 2].map((id) => ({ id, customer_name: '홍길동', phone: '010-0000-0001', product: '<i>옷장</i>', status: '접수' }));

const modals: string[] = [];
function fakeBootstrap(page: Page, name: string): void {
  (page.window as any).bootstrap = {
    Modal: class {
      show() { modals.push(`${name} 열림`); }
      hide() { modals.push(`${name} 닫힘`); }
    },
  };
}

type Answers = (sent: Sent) => Answer | null;
const listed: Answers = ({ url }) => (url.includes('search-estimates') ? { json: { success: true, estimates: SAVED } } : null);

async function openPair(answer: Answers = listed, more: PageSetup = {}): Promise<{ old: Page; fresh: Page }> {
  const setup: PageSetup = { products, answer: (sent) => answer(sent) ?? listed(sent), ...more };
  const old = await openOldPage(setup);
  const fresh = openNewPage(setup);
  fakeBootstrap(old, '옛것');
  fakeBootstrap(fresh, '새것');
  const from = '../../../../frontend/estimate';
  (await import(`${from}/form/base-rows`)).startBaseRows();
  (await import(`${from}/form/option-rows`)).startAddOptionButton();
  (await import(`${from}/money/coupon-shipping`)).startCouponAndShipping();
  (await import(`${from}/form/notes`)).startNotes();
  void (await import(`${from}/form/products`)).loadProducts();
  (await import(`${from}/saved/save`)).startSaveButton();
  (await import(`${from}/saved/sidebar`)).startSidebar();
  (await import(`${from}/saved/from-url`)).startFromUrl();
  (await import(`${from}/form/base-rows`)).ensureBaseRows();
  await wait(600);
  return { old, fresh };
}

async function wait(ms: number): Promise<void> {
  for (let left = ms; left > 0; left -= 50) {
    vi.advanceTimersByTime(50);
    await settle(1);
  }
  await settle();
}

const PLACES = ['.header-primary', '#savedEstimatesList', '#savedEstimatesLoading', '#noSavedEstimates', '#orderSelectionModal', '#backToOrderBtn', '#notesDisplaySection', '#baseEstimateSection', '#saveEstimateBtn', '#addEstimateBtn', '#finalPrice', '#totalAllFinalPrice'];
const FIELDS = ['#customerName', '#globalCouponValue', '#shippingCost', '.base-width-input', '.base-product-select', '.note-input'];

function look(page: Page): unknown {
  const clean = (one: unknown): string => JSON.stringify(one)
    // 정해진 모양은 새 화면에서 클래스로 주고, 옛 화면이 만들지만 아무도 안 쓰는 이름은 옮기지 않는다.
    .replace(/saved-estimate-row--fading saved-estimate-row--just-saved",("data-estimate-id=\d+")/g, '짚음",$1').replace(/saved-estimate-row--fading",("data-estimate-id=\d+")/g, '흐려짐",$1')
    .replace(/",("data-estimate-id=\d+"),"style=transition: ?box-shadow 0?\.3s, ?border-color 0?\.3s; ?box-shadow: 0 0 0 3px #28a745aa; ?border-color: ?#28a745;?"/g, ' 짚음",$1')
    .replace(/",("data-estimate-id=\d+"),"style=transition: ?box-shadow 0?\.3s, ?border-color 0?\.3s;?"/g, ' 흐려짐",$1')
    .replace(/ saved-estimate-badge/g, '')
    .replace(/"style=(max-width: ?140px;?|font-size: ?0?\.7rem;? ?vertical-align: ?middle;?)",?/g, '').replace(/,\]/g, ']');
  const place = (selector: string) => clean(shape(page.document.querySelector(selector)));
  return {
    places: Object.fromEntries(PLACES.map((selector) => [selector, place(selector)])),
    fields: FIELDS.map((selector) => page.document.querySelector<HTMLInputElement>(selector)?.value),
    included: page.document.querySelector<HTMLInputElement>('#shippingIncluded')!.checked,
    options: page.document.querySelectorAll('.additional-option-item').length,
    address: page.window.location.search,
    said: page.said,
    sent: page.sent.map((one) => JSON.parse(JSON.stringify(one).replace(/_t=\d+/, '_t=').replace(/"id":"(?!est_1")[^"]+"/g, '"id":"새 번호"'))),
  };
}

async function both({ old, fresh }: { old: Page; fresh: Page }, act: (page: Page) => void, ms = 600): Promise<void> {
  act(old);
  act(fresh);
  await wait(ms);
  expect(look(fresh)).toEqual(look(old));
}

beforeEach(() => {
  vi.resetModules();
  modals.length = 0;
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it('목록을 그리고 이름으로 찾는다', async () => {
  const pair = await openPair();
  await both(pair, () => {});
  expect(pair.fresh.document.querySelectorAll('.saved-estimate-row')).toHaveLength(5);
  await both(pair, (page) => {
    page.document.querySelector<HTMLInputElement>('#sidebarSearchInput')!.value = '홍 길동&';
    click(page, '#sidebarSearchBtn');
  });
  await both(pair, (page) => click(page, '#refreshEstimatesBtn'));
});

it.each<[string, Answer]>([
  ['하나도 없을 때', { json: { success: true, estimates: [] } }],
  ['거절당했을 때', { status: 403, json: { success: false, message: '권한이 없습니다' } }],
  ['까닭 없이 넘어졌을 때', { status: 500, json: {} }],
  ['성공이 아닌 답', { json: { success: false, message: '지금은 안 됩니다' } }],
])('목록: %s', async (_name, answer) => {
  await both(await openPair(({ url }) => (url.includes('search-estimates') ? answer : null)), () => {});
});

it.each([0, 1, 2, 3, 4])('%i번째 견적을 불러온다', async (index) => {
  const pair = await openPair();
  await both(pair, (page) => page.document.querySelectorAll<HTMLElement>('.load-estimate-btn')[index]!.click());
  await both(pair, (page) => click(page, '#saveEstimateBtn'), 4000);
});

it('배송비 포함이 빈 값(null)으로 저장된 견적은 끈 것으로 연다', async () => {
  // 브라우저는 checked 에 null 을 넣으면 끄지만 happy-dom 은 처음 값으로 되돌린다. 그래서 옛 화면과 견주지 않고 새 화면만 본다.
  const empty = { ...SAVED[4], estimate_data: { estimates: [{}], shipping_cost: 7000, shipping_included: null } };
  const { fresh } = await openPair(({ url }) => (url.includes('search-estimates') ? { json: { success: true, estimates: [empty] } } : null));
  click(fresh, '.load-estimate-btn');
  await wait(600);
  expect(fresh.document.querySelector<HTMLInputElement>('#shippingIncluded')!.checked).toBe(false);
});

it('불러오기와 지우기를 물었을 때 그만두면 아무것도 하지 않는다', async () => {
  const pair = await openPair(undefined, { confirm: false });
  await both(pair, (page) => click(page, '.load-estimate-btn'));
  await both(pair, (page) => click(page, '.delete-estimate-btn'));
});

it.each<[string, Answer]>([
  ['지운다', { json: { success: true } }],
  ['막힌다', { status: 409, json: { success: false, message: '이미 쓰고 있습니다' } }],
  ['까닭 없이 안 된다', { json: { success: false } }],
])('지우기: %s', async (_name, answer) => {
  const pair = await openPair(({ method }) => (method === 'DELETE' ? answer : null));
  await both(pair, (page) => click(page, '.delete-estimate-btn'));
});

it.each<[string, unknown[] | null, Answer]>([
  ['주문이 없다', [], { json: {} }],
  ['주문이 하나', ORDERS.slice(0, 1), { json: { success: true } }],
  ['하나인데 막힌다', ORDERS.slice(0, 1), { status: 400, json: { success: false, message: '이미 이어진 주문입니다' } }],
  ['여럿 가운데 고른다', ORDERS, { json: { success: true } }],
  ['주문을 못 찾는다', null, { json: {} }],
])('주문과 잇기: %s', async (_name, orders, answer) => {
  const pair = await openPair(({ url }) => {
    if (url.includes('search-orders')) return { json: orders ? { success: true, orders } : { success: false } };
    return url.includes('match-order') ? answer : null;
  });
  await both(pair, (page) => click(page, '.match-order-btn'));
  if (orders?.length !== 2) return;
  await both(pair, (page) => page.document.querySelectorAll<HTMLElement>('.select-order-btn')[1]!.click());
  expect(modals.filter((one) => one.startsWith('새것'))).toEqual(['새것 열림', '새것 닫힘']);
});

function write(page: Page, name = '홍길동'): void {
  type(page, '#customerName', name);
  type(page, '.base-product-select', String(closet.id));
  type(page, '.base-width-input', '2,400');
  type(page, '#globalCouponValue', '20,000');
  type(page, '#shippingCost', '55,000');
}

it.each<[string, Answer]>([
  ['된다', { json: { success: true, message: '견적이 저장되었습니다.', estimate_id: 11 } }],
  ['막힌다', { status: 400, json: { success: false, message: '고객명을 확인하세요' } }],
  ['까닭 없이 안 된다', { status: 500, json: { success: false } }],
])('저장: %s', async (_name, answer) => {
  const pair = await openPair(({ method, url }) => (method === 'POST' && url.includes('save-estimate') ? answer : null));
  await both(pair, (page) => click(page, '#saveEstimateBtn'));
  await both(pair, (page) => type(page, '#customerName', '홍길동'));
  await both(pair, (page) => click(page, '#saveEstimateBtn'));
  await both(pair, write);
  await both(pair, (page) => click(page, '#saveEstimateBtn'), 0);
  await both(pair, () => {}, 500);
  await both(pair, () => {}, 4000);
});

it('주문에서 열어 저장하면 이어서 그 견적을 고친다', async () => {
  const pair = await openPair(({ method }) => (method === 'POST' ? { json: { success: true, message: '됨', estimate_id: 77 } } : null), { search: '?order_id=5&customer_name=%EA%B9%80%EC%B2%A0%EC%88%98' });
  await both(pair, (page) => write(page));
  await both(pair, (page) => click(page, '#saveEstimateBtn'));
  await both(pair, (page) => click(page, '#saveEstimateBtn'));
  expect(pair.fresh.sent.filter((one) => one.method === 'POST').map((one) => (one.body as any).estimate_id)).toEqual([null, 77]);
});

it.each<[string, PageSetup, Answer | null]>([
  ['견적 번호', { search: '?estimate_id=11' }, { json: { success: true, estimate: SAVED[0] } }],
  ['없는 견적', { search: '?estimate_id=99' }, { status: 404, json: { success: false, message: '없습니다' } }],
  ['거절', { search: '?estimate_id=99&order_id=3' }, { json: { success: false, message: '권한이 없습니다' } }],
  ['제품을 못 받음', { search: '?estimate_id=11', products: [] }, { json: { success: true, estimate: SAVED[0] } }],
  ['끼운 화면', { search: '?embedded=1&order_id=3&customer_name=%20%EA%B9%80%20', embedded: true }, null],
])('주소로 열기: %s', async (_name, setup, answer) => {
  const pair = await openPair(({ url }) => (/estimate\/\d+$/.test(url) ? answer : null), setup);
  await both(pair, () => {}, 7000);
  await both(pair, (page) => {
    for (const [origin, data] of [[page.window.location.origin, { type: 'foms:wdc:set-customer-name', customerName: ' 이영희 ' }], ['https://other.test', { type: 'foms:wdc:set-customer-name', customerName: '남' }], [page.window.location.origin, null]] as const) {
      const event = new (page.window as any).Event('message');
      Object.assign(event, { origin, data });
      page.window.dispatchEvent(event);
    }
  });
});
