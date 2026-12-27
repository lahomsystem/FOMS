/** 적고 있는 견적의 금액 칸을 옛 화면과 새 화면에 나란히 그려 견준다. 줄은 옛 화면에 넣고, 새 모듈에는 옛 읽기 함수가 돌려준 값을 준다. */

import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { BaseComponent, EstimateItem, OptionRow, Product } from '../../../../frontend/estimate/base/types';
import { PRODUCTS } from '../twin/cases';
import { openNewPage, openOldPage, shape, type OldPage, type Page } from '../twin/page';

const read = vi.hoisted(() => ({
  bases: vi.fn<() => BaseComponent[]>(), options: vi.fn<() => OptionRow[]>(), notes: vi.fn<() => string>(),
}));
vi.mock('../../../../frontend/estimate/form/base-rows', () => ({ readBaseRows: read.bases }));
vi.mock('../../../../frontend/estimate/form/option-rows', () => ({ readOptionRows: read.options }));
vi.mock('../../../../frontend/estimate/form/notes', () => ({ collectNotes: read.notes }));

const products = PRODUCTS.filter((one): one is Product => Boolean(one));
const PARTS = ['#baseEstimateSection', '.col-lg-5', '#totalEstimatesSummary'];

interface Case {
  components: BaseComponent[];
  options?: OptionRow[];
  coupon?: string;
  estimates?: EstimateItem[];
  editing?: string;
  noProducts?: boolean;
  notes?: string;
  /** 화면에 없을 수도 있는 자리. */
  without?: string[];
}

const dress = (more: BaseComponent = {}): BaseComponent => ({ mode: 'select', productId: 9005, widthInput: '2400', additionalFees: [], ...more });
const direct = (amount: number): BaseComponent => ({ mode: 'direct', widthInput: '', additionalFees: [{ name: '운반', amount }] });
const manual = (pricing_type: string): BaseComponent => ({
  mode: 'manual', widthInput: '1800', manualName: '주문 제작', additionalFees: [],
  manualPricing: { pricing_type, price_1m: 300000, price_30cm: 84400, price_1cm: 2820 },
});
const kept: EstimateItem[] = [{ id: 'est_1', productName: '옷방', widthMm: 0, basePrice: 500000, additionalPrice: 0, options: [] }];
const lamp: OptionRow[] = [{ name: '조명', price: 15000, quantity: 2 }, { name: '서랍장', price: 33000, quantity: 1 }, { name: '조명', price: 15000, quantity: 1 }];

const CASES: Record<string, Case> = {
  '제품 하나': { components: [dress()] },
  '제품 하나와 옵션과 비고': { components: [dress()], options: lamp, notes: '현관 비밀번호는 미리 여쭙기' },
  '구성품 셋': { components: [dress(), manual('30cm'), direct(30000)], options: lamp },
  '미터로 직접 적은 단가': { components: [manual('1m')] },
  '추가금만': { components: [direct(45000)] },
  '최소 가로가 있는 제품': { components: [dress({ productId: 9001, widthInput: '900' })] },
  '가로를 읽지 못함': { components: [dress({ widthInput: '가로 모름' })] },
  '구성품 없음': { components: [] },
  '구성품 없는데 담아 둔 견적과 옵션이 있음': { components: [], options: lamp, estimates: kept },
  '아직 아무것도 고르지 않음': { components: [{ mode: 'select' }] },
  '아무것도 고르지 않고 옵션만': { components: [{ mode: 'select' }], options: lamp },
  '0원 제품': { components: [dress({ productId: 9008 })] },
  '0원 제품인데 담아 둔 견적이 있음': { components: [dress({ productId: 9008 })], estimates: kept },
  '제품 목록이 아직 없음': { components: [dress({ additionalFees: [{ name: '운반', amount: 20000 }] })], noProducts: true },
  '제품 목록이 없어도 직접 적은 단가': { components: [manual('30cm')], noProducts: true },
  '쿠폰 0': { components: [dress()], coupon: '0' },
  '쿠폰 빈칸': { components: [dress()], coupon: '' },
  '쿠폰이 견적보다 큼': { components: [direct(5000)], coupon: '9,000,000' },
  '쿠폰이 숫자가 아님': { components: [dress()], coupon: '만원' },
  '쿠폰이 0원 아래': { components: [dress()], coupon: '-5000' },
  '고치는 중인 견적': { components: [dress()], estimates: kept, editing: 'est_1' },
  '고치는 중인데 0원': { components: [dress({ productId: 9008 })], estimates: kept, editing: 'est_1' },
  '쿠폰 칸이 없는 화면': { components: [dress()], without: ['#globalCouponValue'] },
  '덧붙인 글 자리가 없는 화면': { components: [dress()], without: ['#currentQuoteUnitPriceMeta', '#finalPrice', '#couponInfo'] },
};

let old: OldPage;
let fresh: Page;
let logged: unknown[][];

beforeEach(async () => {
  // 화면을 켜고 0.5초 뒤에 저절로 도는 셈은 여기서 볼 것이 아니다.
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  logged = [];
  for (const level of ['warn', 'error'] as const) {
    vi.spyOn(console, level).mockImplementation((...words: unknown[]) => void logged.push([level, ...words.map(String)]));
  }
  vi.spyOn(console, 'log').mockImplementation(() => undefined);
  old = await openOldPage({ products });
  fresh = openNewPage({ products });
  vi.resetModules();
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

const plain = <T>(value: T): T => JSON.parse(JSON.stringify(value)) as T;

/** 두 화면을 같은 데서 출발시킨다. 줄은 옛 화면이 그린다. */
async function setUp(given: Case) {
  const state = await import('../../../../frontend/estimate/state');
  const { names, document: page } = old;
  names.WdCalculatorProductsState.setProducts(given.noProducts ? [] : products);
  names.WdCalculatorEstimatesState.setEstimates(plain(given.estimates ?? []));
  names.WdCalculatorEditingEstimateId.setEditingEstimateId(given.editing ?? null);
  names.WdCalculatorBaseComponentsUI.ensureBaseComponentsUI(given.components);
  if (!given.components.length) page.querySelector('#baseComponentsContainer')!.innerHTML = '';
  names.WdCalculatorAdditionalOptionsUI.loadAdditionalOptionRows(page.querySelector('#additionalOptionsContainer'), given.options ?? []);
  state.setProducts(given.noProducts ? [] : products);
  state.setEstimates(plain(given.estimates ?? []));
  state.setEditingEstimateId(given.editing ?? null);
  read.bases.mockImplementation(() => plain(names.WdCalculatorBaseComponentsUI.readBaseComponentsFromUI()));
  read.options.mockImplementation(() => plain(names.WdCalculatorAdditionalOptionsUI.readAdditionalOptionRowsFromUI()));
  fresh.document.body.innerHTML = page.body.innerHTML;
  for (const one of [old, fresh]) {
    for (const selector of given.without ?? []) one.document.querySelector(selector)!.remove();
    const coupon = one.document.querySelector<HTMLInputElement>('#globalCouponValue');
    if (coupon) coupon.value = given.coupon ?? '11,000';
  }
}

/** 화면 모양 · 뜬 알림 · 남긴 기록 · 돌려준 값을 한데 모은다. */
function outcome(page: Page, work: () => unknown) {
  logged = [];
  page.said.length = 0;
  const gave = work();
  return { gave: plain(gave ?? null), said: [...page.said], logged, screen: PARTS.map((part) => shape(page.document.querySelector(part))) };
}

it.each(Object.keys(CASES))('금액 칸과 담을 견적이 같다: %s', async (name) => {
  const given = CASES[name]!;
  await setUp(given);
  const notes = given.notes ?? '';
  read.notes.mockReturnValue(notes);
  const before = old.names.WdCalculatorCurrentEstimateOrchestration;
  before.configure({ collectNotes: () => notes });
  const after = await import('../../../../frontend/estimate/money/show-current');

  expect(outcome(fresh, after.calculateEstimate)).toEqual(outcome(old, before.calculateEstimate));
  expect(outcome(fresh, after.collectCurrentEstimate)).toEqual(outcome(old, before.collectCurrentEstimate));
  expect(after.isWaitingForProducts()).toBe(before.isWaitingForProducts());
});

it('견준 화면이 빈 화면이 아니다', async () => {
  await setUp(CASES['제품 하나']!);
  read.notes.mockReturnValue('');
  const { calculateEstimate, collectCurrentEstimate } = await import('../../../../frontend/estimate/money/show-current');
  calculateEstimate();
  expect(fresh.document.querySelector('#finalPrice')!.textContent).toBe('788,200원');
  expect(collectCurrentEstimate()).toMatchObject({ displayName: '시험 옷방 2,400mm', basePrice: 799200, totalPrice: 799200, notes: '' });
});

it('가로를 읽지 못하면 까닭을 한 번 알리고 화면은 그대로 둔다', async () => {
  await setUp(CASES['가로를 읽지 못함']!);
  const { calculateEstimate, collectCurrentEstimate } = await import('../../../../frontend/estimate/money/show-current');
  const before = shape(fresh.document.body);
  calculateEstimate();
  expect(fresh.said).toEqual(['알림: 가로(mm) 형식을 확인하세요: 가로 모름']);
  expect(shape(fresh.document.body)).toEqual(before);
  expect(collectCurrentEstimate()).toBeNull();
});
