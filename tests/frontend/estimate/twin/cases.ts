/** 옛 셈과 새 셈에 똑같이 넣을 값. 씨를 고정해 돌릴 때마다 같다. 이름은 모두 지어낸 것이다. */

import { readFileSync } from 'node:fs';
import type { AdditionalFee, BaseComponent, EstimateItem, OptionRow, Product, SavedEstimate } from '../../../../frontend/estimate/base/types';

/** 화면에 적은 글을 값으로 바꾸는 도구. 옛것과 새것이 저마다 제 도구로 바꾼다. */
export interface Readers {
  resolveBaseWidthFromInput(raw: unknown): { widthInput: string; widthMm: number };
  parsePrice(raw: string): number;
  computeAutoPrice1cmFrom30cm(price30: number): number;
}

export interface EstimateCase {
  components: BaseComponent[];
  options: (OptionRow | null)[] | null;
}

export interface TotalsCase {
  estimates: (EstimateItem | null)[] | null;
  coupon: unknown;
  shipping: unknown;
  included: unknown;
}

/** 옛 저장 값에는 정해 둔 모양과 다른 값이 있다. */
function odd<T>(value: unknown): T {
  return value as T;
}

const SEED_PRODUCTS = (JSON.parse(readFileSync('data/products.json', 'utf8')) as { products: Product[] }).products;

const MADE_PRODUCTS: Product[] = [
  { id: 9001, name: '시험 슬라이딩', category: '슬라이딩', pricing_type: '30cm', price_30cm: 102000, price_1cm: 3400 },
  { id: 9002, name: '시험 붙박이장', category: '붙박이장', pricing_type: '30cm', price_30cm: 84400, price_1cm: 2820 },
  { id: 9003, name: '시험 붙박이 미터', category: '붙박이장', pricing_type: '1m', price_1m: 333333 },
  { id: 9004, name: '시험 둘 다', category: '붙박이 슬라이딩', pricing_type: '1m', price_1m: 410000 },
  { id: 9005, name: '시험 옷방', category: '드레스룸', pricing_type: '30cm', price_30cm: '99900', price_1cm: '3330' },
  { id: '9006', name: '글 번호', pricing_type: '1m', price_1m: 123456.7 },
  { id: 'made-7', name: '글자 번호', pricing_type: '1m', price_1m: 200000 },
  { id: 9008, name: '모르는 방식', pricing_type: '2m', price_1m: 500000, price_30cm: 90000, price_1cm: 3000 },
  { id: 9009, name: '방식 없음', price_1m: 500000 },
  { id: 9010, name: '빈 단가 30', pricing_type: '30cm' },
  { id: 9011, name: '빈 단가 미터', pricing_type: '1m', price_1m: null },
  { id: 9012, name: '글자 단가', pricing_type: '1m', price_1m: '미정' },
  { id: 9013, name: '마이너스 단가', pricing_type: '30cm', price_30cm: -30000, price_1cm: -1000 },
  odd({ id: 9014, category: '붙박이장', pricing_type: '30cm', price_30cm: 84400, price_1cm: 0 }),
  { id: 9015, name: '아무 단가도 없음', pricing_type: '' },
  { id: 9001, name: '번호가 겹친 제품', pricing_type: '1m', price_1m: 1 },
];

export const PRODUCTS: (Product | null)[] = [null, ...SEED_PRODUCTS, ...MADE_PRODUCTS];

export const WIDTH_TEXTS: unknown[] = [
  '0', '', '0.0', '-900', 0, null, undefined, '1', '9', '10', '11', '299', '300', '301', '309', '310', '311', '599', '600', '601',
  '1499', '1500', '1501', '2399', '2400', '2401', '2700', '2840', '2841', '2849', '2850', '2851', '2999', '3000', '1800.4', '1800.5',
  '4120+4121+2354', '1200+800', '1200,800', '5700(2402+1864)', ' 2,400 ', '1200+', '3600mm', '987654321', '1.2.3', 2410,
];
const UNREADABLE = ['abc', '가로 모름', '...', '(2400)', '-', '00', '0 0', '+', '0+0'];

const OPTION_NAMES = ['서랍장', '거울 > 전신', '조명', '서랍장', '', null];
const OPTION_PRICES = [0, 1, 15000, 33000, 12345.6, -5000, '20000', '2만원', '', null, undefined, 99999999];
const QUANTITIES = [0, 1, 2, 3, 10, 0.5, 1.3, -1, 100000, '2', '두 개', '', null, undefined];
const FEES: (AdditionalFee | string)[] = [
  { name: '이름만' }, { name: '이름과 0원', amount: 0 }, { amount: 30000 }, { name: '', amount: 5000 }, { name: '코너', amount: 45000 },
  { name: '깎음', amount: -20000 }, { name: '글 금액', amount: '7000' }, { name: '못 읽음', amount: '7,000' }, { name: '소수', amount: 0.1 }, '깨진 값',
];
const MANUAL_PRICES = ['0', '', '84,400원', '100', '299', '300', '301', '99,990', '1', '-5000', '123456789'];
const MANUAL_NAMES = ['', ' ', '주문 제작', ' 앞뒤 빈칸 ', null, undefined];

export type Pick1 = <T>(from: readonly T[]) => T;

/** 씨가 같으면 늘 같은 차례로 고른다. */
export function picker(seed: number): Pick1 {
  let state = seed;
  return (from) => {
    state = (state + 0x6d2b79f5) | 0;
    let mixed = Math.imul(state ^ (state >>> 15), 1 | state);
    mixed = (mixed + Math.imul(mixed ^ (mixed >>> 7), 61 | mixed)) ^ mixed;
    return from[((mixed ^ (mixed >>> 14)) >>> 0) % from.length] as (typeof from)[number];
  };
}

function several<T>(pick: Pick1, counts: readonly number[], make: () => T): T[] {
  return Array.from({ length: pick(counts) }, make);
}

function manual(pick: Pick1, read: Readers, width: unknown): BaseComponent {
  const price = read.parsePrice(pick(MANUAL_PRICES));
  const manualPricing = pick([
    { pricing_type: '1m', price_1m: price },
    { pricing_type: '30cm', price_30cm: price, price_1cm: read.computeAutoPrice1cmFrom30cm(price) },
    { price_30cm: price, price_1cm: pick([0, 2820, '3000']) },
    { pricing_type: 'x', price_30cm: String(price), price_1cm: 1, price_1m: 7 },
    null,
  ]);
  return { mode: 'manual', ...read.resolveBaseWidthFromInput(width), manualName: pick(MANUAL_NAMES), manualPricing };
}

function component(pick: Pick1, read: Readers): BaseComponent {
  const width = pick(pick([WIDTH_TEXTS, WIDTH_TEXTS, WIDTH_TEXTS, WIDTH_TEXTS, WIDTH_TEXTS, WIDTH_TEXTS, UNREADABLE]));
  const additionalFees = pick([true, true, false])
    ? several(pick, [0, 0, 1, 2, 3], () => pick(FEES) as AdditionalFee) : pick([null, undefined, odd<AdditionalFee[]>({}), odd<AdditionalFee[]>('글')]);
  const kind = pick(['select', 'select', 'select', 'manual', 'manual', 'direct', 'stored']);
  if (kind === 'manual') return { ...manual(pick, read, width), additionalFees };
  if (kind === 'direct') return { mode: 'direct', productId: null, ...read.resolveBaseWidthFromInput(width), additionalFees };
  const productId = pick([...PRODUCTS.map((product) => product?.id), '2', '', null, 777777]);
  // 글을 거치지 않고 저장된 값을 그대로 연 견적이다.
  if (kind === 'stored') return { productId, widthMm: pick([2400, '2400', 1800.55, ' 900 ', '2,400', Infinity, -1, null]), additionalFees };
  return { mode: 'select', productId, ...read.resolveBaseWidthFromInput(width), additionalFees };
}

function optionRow(pick: Pick1): OptionRow | null {
  if (pick([false, false, false, false, false, false, true])) return null;
  return { name: pick(OPTION_NAMES), price: pick(OPTION_PRICES), quantity: pick(QUANTITIES) };
}

/** 셈이 멈추는 값과, 섞어서는 잘 나오지 않는 값. */
function rareCases(): EstimateCase[] {
  const broken = [null, [null], [{ additionalFees: [null] }], [{ widthInput: '못 읽음' }, null]];
  const infinite = [{ name: '한없이', price: Infinity, quantity: 1 }, { name: '한없이', price: 1, quantity: -Infinity }];
  const zero = [{ name: '기본 구성', price: 0, quantity: -1 }];
  return [...broken.map((components) => ({ components: odd<BaseComponent[]>(components), options: [] })),
    { components: [], options: infinite }, { components: [], options: zero }, { components: [], options: null }];
}

/** 제품마다 가로를 모두 넣어 보고, 구성품과 옵션을 마음대로 섞은 것을 `mixed` 건 더한다. */
export function estimateCases(read: Readers, mixed: number): EstimateCase[] {
  const everyWidth = PRODUCTS.flatMap((product) => WIDTH_TEXTS.map((width) => ({
    components: [{ mode: 'select', productId: product?.id, ...read.resolveBaseWidthFromInput(width), additionalFees: [] }], options: [],
  })));
  const pick = picker(20260301);
  const byHand = WIDTH_TEXTS.flatMap((width) => Array.from({ length: 12 }, () => ({ components: [manual(pick, read, width)], options: [] })));
  const mixedOnes = Array.from({ length: mixed }, () => ({
    components: several(pick, [1, 1, 2, 3, 4], () => component(pick, read)),
    options: several(pick, [0, 1, 2, 3, 4, 5], () => optionRow(pick)),
  }));
  return [...everyWidth, ...byHand, ...mixedOnes, ...rareCases()];
}

/** 쿠폰과 운임을 섞어 견적 0~6개를 더한다. */
export function totalsCases(count: number): TotalsCase[] {
  const pick = picker(777);
  const amounts = [0, 10, 4000, 11000, 844000, 1234567.8, -3000, '500000', '5만', null, undefined, NaN, Infinity];
  const estimate = () => pick([true, true, true, true, true, false]) ? { basePrice: pick(amounts), additionalPrice: pick(amounts) } : null;
  return Array.from({ length: count }, () => ({
    estimates: pick([false, false, false, false, false, false, false, true]) ? null : several(pick, [0, 1, 2, 3, 4, 5, 6], estimate),
    coupon: pick([11000, 11000, 0, 1e12, '11000', '만원', -5000, null, undefined, 10999.5]),
    shipping: pick([0, 50000, '30000', '착불', null, undefined, -1000, Infinity]),
    included: pick([true, false, undefined, null, 0, 'false']),
  }));
}

/** 옛 모양과 지금 모양의 저장된 견적. 구성품을 나누어 적기 전 것과 칸이 빠진 것도 있다. */
export function savedCases(count: number): (SavedEstimate | null)[] {
  const pick = picker(4242);
  const ids = () => pick([...PRODUCTS.map((product) => product?.id), '', null, undefined, 0, '2', 777777]);
  const priced = () => ({ price_1m: pick([0, 650000, '글']), price_30cm: pick([0, 84400, Infinity]), price_1cm: pick([0, 2820]) });
  const part = () => pick([
    { mode: 'select', productId: ids() }, { mode: 'select', productId: ids(), product_id: ids() }, { product_id: ids() }, null, {},
    { mode: 'manual', manualPricing: { pricing_type: pick(['1m', '30cm', '', 'x']), ...priced() }, productId: ids() }, { mode: 'manual', productId: ids() },
  ]);
  const estimate = () => pick<unknown>([
    { baseComponents: several(pick, [0, 1, 2, 4], part), productId: ids() }, { productId: ids(), widthMm: 2400 },
    { product_id: ids(), widthMm: '900' }, { baseComponents: null, productId: ids(), product_id: ids() }, null, {},
  ]);
  return Array.from({ length: count }, () => odd<SavedEstimate | null>(pick<unknown>([
    ...Array.from({ length: 12 }, () => ({ estimate_data: { estimates: several(pick, [0, 1, 2, 3, 6], estimate) } })),
    null, {}, { estimate_data: null }, { estimate_data: { estimates: '글' } },
  ])));
}
