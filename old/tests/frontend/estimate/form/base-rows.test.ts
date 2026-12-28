/** 구성품 줄. 옛 화면과 새 화면에 같은 일을 하고 모양 · 읽은 값 · 다시 셈한 때를 견준다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Product } from '../../../../frontend/estimate/base/types';
import type { StoredComponent } from '../../../../frontend/estimate/form/base-rows';
import { PRODUCTS, WIDTH_TEXTS } from '../twin/cases';
import { click, openNewPage, openOldPage, shape, type, type OldPage, type Page } from '../twin/page';

const calculateEstimate = vi.hoisted(() => vi.fn());
vi.mock('../../../../frontend/estimate/money/show-current', () => ({ calculateEstimate }));

const LIST = '#baseComponentsContainer';
const SPIKY: Product[] = [
  { id: 1, name: '<b>"굵은" & \'장\'</b>', category: '분류 "가" <i>', pricing_type: '1m', price_1m: 10 },
  { id: 2, name: '분류 없음 나' },
  { id: '3"', name: '분류 없음 가', category: '  ' },
  { id: 4, name: '', category: ' 분류 나 ' },
];

/** 옛 화면은 모양을 `display:none;` 으로 적고 비었을 때도 칸을 남긴다. 빈칸과 빈 `style` 은 같은 것으로 본다. */
function look(page: Page): unknown {
  return JSON.parse(JSON.stringify(shape(page.document.querySelector(LIST))).replace(/"style=display: ?none;?"/g, '"숨김"').replace(/"style=",?/g, '').replace(/,\]/g, ']'));
}

/** 다시 셈할 때 화면에 어떤 값이 있었는지. 셈하는 때가 어긋나면 달라진다. */
function moment(page: Page): string {
  const fields = Array.from(page.document.querySelectorAll<HTMLInputElement>(`${LIST} input, ${LIST} select`), ({ value }) => value);
  const modes = Array.from(page.document.querySelectorAll<HTMLElement>('.base-component-row'), (row) => row.dataset.mode);
  return [...modes, ...fields, page.document.querySelector(LIST)!.textContent!.replace(/\s+/g, '')].join('|');
}

type Rows = typeof import('../../../../frontend/estimate/form/base-rows');
interface Pair {
  old: OldPage;
  fresh: Page;
  ui: any;
  rows: Rows;
  calculated: { old: string[]; fresh: string[] };
  give(products: (Product | null)[]): void;
  both(act: (page: Page) => void): void;
  same(): void;
}

async function openPair(first: (Product | null)[] = PRODUCTS): Promise<Pair> {
  const old = await openOldPage({ still: true });
  // 금액 칸에 쉼표를 넣는 일은 다른 모듈의 몫이라 옛 화면의 문서까지 올라가지 않게 막는다.
  for (const name of ['input', 'change']) old.document.body.addEventListener(name, (event) => event.stopPropagation());
  const fresh = openNewPage();
  const state = await import('../../../../frontend/estimate/state');
  const rows = await import('../../../../frontend/estimate/form/base-rows');
  const ui = old.names.WdCalculatorBaseComponentsUI;
  const calculated: Pair['calculated'] = { old: [], fresh: [] };
  let products = first;
  ui.configure({ getProducts: () => products, getCalculateEstimate: () => () => calculated.old.push(moment(old)) });
  calculateEstimate.mockImplementation(() => calculated.fresh.push(moment(fresh)));
  ui.initBaseComponentsLiveInteractions();
  rows.startBaseRows();
  const give = (next: (Product | null)[]) => {
    products = next;
    state.setProducts(next as Product[]);
  };
  give(first);
  const same = () => {
    expect(look(fresh)).toEqual(look(old));
    expect(rows.readBaseRows()).toEqual(JSON.parse(JSON.stringify(ui.readBaseComponentsFromUI())));
    // 읽을 때도 1cm 단가 칸을 다시 적는다.
    expect(look(fresh)).toEqual(look(old));
    expect(calculated.fresh).toEqual(calculated.old);
  };
  const both = (act: (page: Page) => void) => {
    act(old);
    act(fresh);
    same();
  };
  return { old, fresh, ui, rows, calculated, give, both, same };
}

function draw({ ui, rows }: Pair, components?: unknown): void {
  ui.ensureBaseComponentsUI(components);
  rows.ensureBaseRows(components as StoredComponent[]);
}

beforeEach(() => {
  vi.resetModules();
  calculateEstimate.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('그리기', () => {
  it('제품은 분류로 묶고 분류 없는 것을 먼저 놓으며, 이름의 꺾쇠와 따옴표는 글자로만 보인다', async () => {
    const pair = await openPair(SPIKY);
    draw(pair);
    pair.same();
    const names = Array.from(pair.fresh.document.querySelectorAll('.base-product-select option'), (one) => one.textContent);
    expect(names).toEqual(['제품을 선택하세요', '분류 없음 가', '분류 없음 나', '<b>"굵은" & \'장\'</b>', '']);
    pair.give(PRODUCTS);
    draw(pair);
    pair.same();
  });

  it('저장된 견적의 갖가지 줄을 옛 화면과 같게 그리고 읽는다', async () => {
    const pair = await openPair();
    const fees = [{ name: '코너 "안쪽" <b>', amount: 45000 }, { name: null, amount: '7,000' }, { amount: 0 }, { name: '깎음', amount: -20000 }];
    const pricings = [
      null, {}, { pricing_type: '1m', price_1m: 330000 }, { pricing_type: '1m', price_1m: 0 }, { pricing_type: '30cm', price_30cm: 187000 },
      { price_30cm: '84,400', price_1cm: 0 }, { price_30cm: 84400, price_1cm: null }, { price_30cm: 0 }, { pricing_type: '이상함', price_30cm: 187000.5, price_1m: '9' },
    ];
    draw(pair, [
      ...pricings.map((manualPricing) => ({ mode: 'manual', manualPricing, manualName: '주문 <제작> "가"', widthMm: 2400, additionalFees: fees })),
      { mode: 'manual', manualName: 0 }, { mode: 'direct', productId: 9001, widthInput: '1200+800', additionalFees: fees },
      { mode: 'select', productId: 9001, widthInput: ' 1200+800 ', widthMm: 2000 }, { mode: 'select', productId: '9006', widthInput: '  ', widthMm: 900 },
      { mode: 'select', productId: 'made-7', widthMm: 0 }, { mode: 'select', productId: 777777 }, { mode: '모르는 방식', productId: 9002 }, {},
    ]);
    pair.same();
    expect(pair.rows.readBaseRows()).toHaveLength(17);
  });

  it('오래된 견적의 칸 이름도 옛 화면과 같게 다룬다', async () => {
    const pair = await openPair();
    draw(pair, [{ product_id: 9001, additionalFee: 30000 }, { productId: 9002, additionalFee: '5000', additionalFees: [] }, { productId: 9003, additionalFee: 0 }]);
    pair.same();
    expect(pair.rows.readBaseRows().map(({ productId, additionalFees }) => [productId, additionalFees])).toEqual([
      [null, [{ name: '', amount: 30000 }]], [9002, []], [9003, []],
    ]);
  });

  it('줄 정보가 없으면 빈 줄 하나를 두고, 깨진 줄이 있으면 앞 견적을 남기지 않고 멈춘다', async () => {
    const pair = await openPair();
    for (const components of [undefined, null, [], '글']) {
      draw(pair, components);
      pair.same();
      expect(pair.rows.readBaseRows()).toHaveLength(1);
    }
    for (const broken of [[{}, null], [{ additionalFees: '글' }], [{ additionalFees: [null] }]]) {
      expect(() => pair.ui.ensureBaseComponentsUI(broken)).toThrow();
      expect(() => pair.rows.ensureBaseRows(broken as StoredComponent[])).toThrow();
      pair.same();
    }
  });
});

describe('누르고 적기', () => {
  it('줄을 더하고 지운다. 마지막 한 줄은 지워지지 않는다', async () => {
    const pair = await openPair();
    draw(pair);
    pair.both((page) => click(page, '#addBaseComponentBtn'));
    pair.both((page) => type(page, '.base-component-row:last-child .base-product-select', '9002'));
    pair.both((page) => click(page, '.base-remove-btn i'));
    expect(pair.rows.readBaseRows()).toMatchObject([{ productId: 9002 }]);
    const before = pair.calculated.fresh.length;
    pair.both((page) => click(page, '.base-remove-btn'));
    expect(pair.rows.readBaseRows()).toHaveLength(1);
    expect(pair.calculated.fresh).toHaveLength(before);
  });

  it('방식을 바꾸면 쓰는 칸만 보이고 적은 값은 남는다', async () => {
    const pair = await openPair();
    draw(pair, [{ productId: 9001, widthMm: 2400 }]);
    for (const mode of ['direct', 'manual', 'select', 'direct', 'direct', 'select']) pair.both((page) => type(page, '.base-mode-select', mode, ['change']));
    expect(pair.rows.readBaseRows()).toMatchObject([{ mode: 'select', productId: 9001, widthMm: 2400 }]);
    for (const mode of ['manual', 'direct', 'select']) pair.both((page) => click(page, `.base-mode-btn[data-mode="${mode}"]`));
    pair.both((page) => type(page, '.base-mode-select', 'direct'));
    expect(pair.rows.readBaseRows()).toMatchObject([{ mode: 'direct', productId: null, widthMm: 2400 }]);
  });

  it('추가금 줄을 더하고 지우며, 방식을 바꿀 때 빈 줄만 치운다', async () => {
    const pair = await openPair();
    draw(pair, [{ mode: 'direct' }]);
    for (let i = 0; i < 4; i += 1) pair.both((page) => click(page, '.base-add-fee-btn i'));
    const item = (n: number, field: string) => `.base-additional-fee-item:nth-child(${n}) .base-${field}`;
    pair.both((page) => type(page, item(1, 'additional-fee-name'), ' 이름만 '));
    pair.both((page) => type(page, item(2, 'additional-fee-amount'), '7,000원'));
    pair.both((page) => type(page, item(3, 'additional-fee-name'), '   '));
    pair.both((page) => type(page, item(4, 'additional-fee-amount'), '없음'));
    pair.both((page) => type(page, '.base-mode-select', 'select', ['change']));
    expect(pair.fresh.document.querySelectorAll('.base-additional-fee-item')).toHaveLength(2);
    pair.both((page) => click(page, `${item(1, 'remove-fee-btn')} i`));
    expect(pair.rows.readBaseRows()[0]!.additionalFees).toEqual([{ name: '', amount: 7000 }]);
  });

  it('30cm 단가를 적으면 1cm 단가가 따라가고, 단가 방식을 바꾸면 칸이 바뀐다', async () => {
    const pair = await openPair();
    draw(pair, [{ mode: 'manual' }]);
    for (const price of ['187,000', '84400원', '299', '301', '0', '', '-5000', '1.5', '글']) {
      pair.both((page) => type(page, '.base-manual-price30', price, ['input']));
    }
    pair.both((page) => type(page, '.base-manual-price30', '187,000', ['input']));
    expect(pair.fresh.document.querySelector<HTMLInputElement>('.base-manual-price1')!.value).toBe('6,240');
    pair.both((page) => type(page, '.base-manual-pricing-type', '1m', ['change']));
    pair.both((page) => type(page, '.base-manual-price1m', '330,000'));
    expect(pair.rows.readBaseRows()[0]!.manualPricing).toEqual({ pricing_type: '1m', price_1m: 330000 });
    pair.both((page) => {
      page.document.querySelector<HTMLInputElement>('.base-manual-price30')!.value = '90,000';
      type(page, '.base-manual-pricing-type', '30cm', ['change']);
    });
    expect(pair.calculated.fresh[pair.calculated.fresh.length - 1]).toContain('90,000|3,000');
  });

  it('가로 글을 적으면 합이나 잘못 적었다는 글이 보인다', async () => {
    const pair = await openPair();
    draw(pair, [{ productId: 9001 }]);
    for (const width of [...WIDTH_TEXTS, 'abc', '(2400)', '1200+800']) pair.both((page) => type(page, '.base-width-input', String(width ?? ''), ['input']));
    expect(pair.fresh.document.querySelector('.base-width-preview')!.textContent).toBe('= 2,000mm');
  });

  it('줄 바깥을 누르거나 적으면 아무 일도 없다', async () => {
    const pair = await openPair();
    draw(pair);
    pair.both((page) => click(page, LIST));
    pair.both((page) => page.document.querySelector(LIST)!.dispatchEvent(new (page.window as any).Event('change')));
    expect(pair.calculated.fresh).toEqual([]);
  });
});

describe('제품 목록이 늦게 올 때', () => {
  it('고르려던 제품을 적어 두었다가 목록이 오면 고르고, 그 줄만 다시 셈한다', async () => {
    const pair = await openPair([]);
    draw(pair, [{ productId: 9001, widthMm: 2400 }, {}, { productId: 777777 }, { mode: 'direct', productId: 9002 }]);
    pair.same();
    expect(pair.rows.readBaseRows().map((row) => row.productId)).toEqual([9001, null, 777777, null]);
    pair.give(PRODUCTS);
    const refresh = () => {
      pair.ui.updateBaseProductSelectOptions();
      pair.rows.updateProductOptions();
      pair.same();
    };
    refresh();
    expect(pair.rows.readBaseRows().map((row) => row.productId)).toEqual([9001, null, null, null]);
    expect(pair.calculated.fresh).toHaveLength(3);
    refresh();
    pair.give(SPIKY);
    refresh();
    expect(pair.calculated.fresh).toHaveLength(3);
  });
});
