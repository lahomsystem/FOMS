/** 견적 여러 개를 더한 금액 칸을 옛 화면과 새 화면에 나란히 그려 견준다. */

import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { EstimateItem } from '../../../../frontend/estimate/base/types';
import { openNewPage, openOldPage, shape, type OldPage, type Page } from '../twin/page';

const read = vi.hoisted(() => ({ notes: vi.fn<() => string>() }));
vi.mock('../../../../frontend/estimate/form/notes', () => ({ collectNotes: read.notes }));

const PARTS = ['#baseEstimateSection', '.col-lg-5', '#totalEstimatesSummary'];

interface Case {
  estimates: EstimateItem[];
  coupon?: string;
  shipping?: string;
  separate?: boolean;
  editing?: string;
  notes?: string;
  without?: string[];
}

const one: EstimateItem = {
  id: 'est_1', productName: '시험 옷방 2,400mm', widthMm: 0, basePrice: 799200, additionalPrice: 48000,
  options: [{ name: '조명', price: 15000, quantity: 1 }, { name: '서랍장', price: 33000, quantity: 1 }],
};
const two: EstimateItem = {
  id: 7, productName: '복합 기본', widthMm: 2400, basePrice: 1234567.8, additionalPrice: 30000,
  options: [{ name: '조명', price: 15000, quantity: 2 }],
};
/** 칸이 빠지거나 숫자 칸에 글이 든 옛 견적. */
const worn: EstimateItem[] = [
  { basePrice: '500000', additionalPrice: '20000', widthMm: '1800', options: [{ name: '조명', price: '10000', quantity: '2' }] },
  { productName: '옛 견적', widthMm: null, basePrice: null, additionalPrice: '5만', options: [{ name: '조명', price: 5000, quantity: 3 }, { name: '거울' }] },
  { productName: '옵션 칸 없음', widthMm: '미정', basePrice: 10, options: [{ name: '문', price: '2만원', quantity: 1 }, { name: null, price: 1, quantity: 0 }] },
];

const CASES: Record<string, Case> = {
  '견적 0개': { estimates: [] },
  '견적 0개인데 고치는 중': { estimates: [], editing: 'est_1' },
  '견적 하나': { estimates: [one] },
  '견적 여럿': { estimates: [one, two], notes: '사다리차가 있어야 함\n현관이 좁음' },
  '배송비 포함': { estimates: [one, two], shipping: '50,000' },
  '배송비 별도': { estimates: [one, two], shipping: '50,000', separate: true },
  '배송비가 숫자가 아님': { estimates: [one], shipping: '착불' },
  '배송비 빈칸': { estimates: [one], shipping: '' },
  '쿠폰 0': { estimates: [one], coupon: '0', shipping: '30000' },
  '쿠폰 빈칸': { estimates: [one], coupon: '' },
  '쿠폰이 숫자가 아님': { estimates: [one], coupon: '만원' },
  '쿠폰이 합보다 큼': { estimates: [one], coupon: '99,999,999', shipping: '30,000' },
  '고치는 중인 견적': { estimates: [one, two], editing: 'est_1', notes: '고치는 중' },
  '옛 견적': { estimates: [...worn, one] },
  '배송비 칸이 없는 화면': { estimates: [one, two], without: ['#shippingCost', '#shippingIncluded', '#globalCouponValue'] },
  '비고 글 자리가 없는 화면': { estimates: [one], notes: '비고', without: ['#notesDisplay'] },
  '비고 칸이 없는 화면': { estimates: [one], notes: '비고', without: ['#notesDisplaySection'] },
  '합계 칸 일부가 없는 화면': {
    estimates: [one, two], without: ['#finalPrice', '#couponInfo', '#totalAllPrice', '#totalAllFinalPrice', '#totalAllCouponInfo'],
  },
};

let old: OldPage;
let fresh: Page;
let logged: unknown[][];

beforeEach(async () => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  logged = [];
  for (const level of ['warn', 'error'] as const) {
    vi.spyOn(console, level).mockImplementation((...words: unknown[]) => void logged.push([level, ...words.map(String)]));
  }
  vi.spyOn(console, 'log').mockImplementation(() => undefined);
  old = await openOldPage();
  fresh = openNewPage();
  vi.resetModules();
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

async function setUp({ estimates, editing, notes = '', without = [], ...given }: Case) {
  const state = await import('../../../../frontend/estimate/state');
  const { names } = old;
  names.WdCalculatorEstimatesState.setEstimates(JSON.parse(JSON.stringify(estimates)));
  names.WdCalculatorEditingEstimateId.setEditingEstimateId(editing ?? null);
  names.WdCalculatorTotalEstimatesDisplay.configure({ collectNotes: () => notes });
  state.setEstimates(estimates);
  state.setEditingEstimateId(editing ?? null);
  read.notes.mockReturnValue(notes);
  // 전체 합계 칸은 옛 목록 그리기가 만든다. 다른 쿠폰으로 먼저 그려 두어야 셈이 정말 금액을 바꾸는지 보인다.
  const drawn = old.document.querySelector<HTMLInputElement>('#globalCouponValue');
  if (drawn) drawn.value = '777';
  names.WdCalculatorRenderEstimatesList.renderEstimatesList();
  fresh.document.body.innerHTML = old.document.body.innerHTML;
  for (const page of [old, fresh]) {
    const field = (selector: string) => page.document.querySelector<HTMLInputElement>(selector)!;
    field('#globalCouponValue').value = given.coupon ?? '11,000';
    field('#shippingCost').value = given.shipping ?? '0';
    field('#shippingIncluded').checked = !given.separate;
    for (const selector of without) page.document.querySelector(selector)?.remove();
  }
}

function outcome(page: Page, work: () => void) {
  logged = [];
  page.said.length = 0;
  work();
  return { said: [...page.said], logged, screen: PARTS.map((part) => shape(page.document.querySelector(part))) };
}

it.each(Object.keys(CASES))('더한 금액 칸이 같다: %s', async (name) => {
  await setUp(CASES[name]!);
  const { calculateTotalEstimates } = await import('../../../../frontend/estimate/money/show-total');
  const now = outcome(fresh, calculateTotalEstimates);
  expect(now).toEqual(outcome(old, old.names.WdCalculatorTotalEstimatesDisplay.calculateTotalEstimates));
});

it('보이던 비고와 금액은 다음 셈에서 옛 화면과 똑같이 바뀐다', async () => {
  const { calculateTotalEstimates } = await import('../../../../frontend/estimate/money/show-total');
  for (const name of ['견적 여럿', '고치는 중인 견적', '쿠폰 0', '견적 0개', '배송비 별도']) {
    await setUp(CASES[name]!);
    const now = outcome(fresh, calculateTotalEstimates);
    expect(now, name).toEqual(outcome(old, old.names.WdCalculatorTotalEstimatesDisplay.calculateTotalEstimates));
  }
});

it('배송비를 포함하면 받을 돈에 더하고, 별도면 더하지 않는다', async () => {
  const { calculateTotalEstimates } = await import('../../../../frontend/estimate/money/show-total');
  const final = () => fresh.document.querySelector('#totalAllFinalPrice')!.textContent;
  await setUp({ estimates: [one], shipping: '50,000' });
  calculateTotalEstimates();
  expect(final()).toBe('886,200원');
  await setUp({ estimates: [one], shipping: '50,000', separate: true });
  calculateTotalEstimates();
  expect(final()).toBe('836,200원');
});
