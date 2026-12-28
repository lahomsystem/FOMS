/** 옛 계산기와 새 계산기를 통째로 켜고, 같은 일을 시킨 뒤 화면과 담긴 견적을 견준다. */
import { expect, vi } from 'vitest';
import type { EstimateItem, Product } from '../../../../frontend/estimate/base/types';
import type { ChoiceCategory } from '../../../../frontend/estimate/state';
import { openNewPage, openOldPage, settle, shape, type OldPage, type Page, type PageSetup } from '../twin/page';

const products: Product[] = [
  { id: 1, name: '시험 슬라이딩', category: '슬라이딩', pricing_type: '30cm', price_30cm: 102000, price_1cm: 3400 },
  { id: 2, name: '시험 "붙박이" <장>', category: '붙박이장', pricing_type: '1m', price_1m: 333333 },
];
const categories: ChoiceCategory[] = [{ id: 1, name: '서랍', options: [{ id: 1, name: '3단', price: 45000 }, { id: 2, name: '거울 & 등', price: 0 }] }];
const notesCategories: ChoiceCategory[] = [{ id: 1, name: '설치', options: [{ id: 1, name: '사다리차' }] }];

export interface Pair {
  old: OldPage;
  fresh: Page;
  state: typeof import('../../../../frontend/estimate/state');
  /** 두 화면에 같은 일을 하고 견준다. */
  both(act: (page: Page) => void): Promise<void>;
  same(): void;
  /** 저장된 견적을 두 화면에 연다. */
  open(estimates: unknown[], more?: object): Promise<void>;
}

type Listener = Parameters<Document['addEventListener']>;
const listening: Listener[] = [];

/** 시험 문서는 하나라, 앞 시험이 문서에 단 듣기를 떼지 않으면 앞 시험의 모듈이 다음 시험의 누르기를 함께 받는다. */
export function dropListeners(): void {
  for (const [name, listener] of listening.splice(0)) document.removeEventListener(name, listener);
}

async function startNew(): Promise<void> {
  const base = '../../../../frontend/estimate';
  const rows = await import(`${base}/form/base-rows`);
  (await import(`${base}/money/amount-input`)).startAmountInputs();
  rows.startBaseRows();
  (await import(`${base}/form/option-rows`)).startAddOptionButton();
  (await import(`${base}/money/coupon-shipping`)).startCouponAndShipping();
  (await import(`${base}/form/notes`)).startNotes();
  void (await import(`${base}/form/products`)).loadProducts();
  (await import(`${base}/list/add`)).startAddButton();
  (await import(`${base}/list/events`)).startListEvents();
  (await import(`${base}/saved/save`)).startSaveButton();
  (await import(`${base}/saved/sidebar`)).startSidebar();
  rows.ensureBaseRows();
}

/** 새로 만든 번호는 화면마다 다르므로 나온 차례로 바꾼다. */
function numbered(text: string): string {
  const seen: string[] = [];
  return text.replace(/est_\d+_\w+/g, (id) => {
    if (!seen.includes(id)) seen.push(id);
    return `새 견적 ${seen.indexOf(id)}`;
  });
}

interface Shape {
  tag: string;
  attributes: string[];
  children: (Shape | string)[];
}

/** 숨기기와 줄 바꿈 막기는 옛 화면이 `style`, 새 화면이 클래스로 적는다. 카드의 모양은 새 화면에서 CSS 가 준다. */
function attributesOf({ attributes }: Shape, inCard: boolean): string[] {
  return attributes.flatMap((written) => {
    const text = written.replace(/ (wd-cat-src|invisible|text-nowrap|quote-redrawn)(?= |$)/g, '').replace(/^data-option-id=.*/, 'data-option-id=')
      .replace(/^style=display: ?none;?$/, 'style=숨김').replace(/^style=(visibility: ?hidden|white-space: ?nowrap);?$/, 'style=');
    return text === 'style=' || text.startsWith('data-wd-cat-') || (inCard && text.startsWith('style=')) ? [] : [text];
  });
}

/** 고르기 창 단추는 고르기 창 시험이 본다. */
function comparable(one: Shape, inCard = false): unknown {
  const attributes = attributesOf(one, inCard);
  const within = inCard || (attributes.includes('class=card h-100') && attributes.some((text) => text.startsWith('data-estimate-id=')));
  const children = one.children.filter((child) => typeof child === 'string' || !child.attributes.some((text) => text.startsWith('class=wd-cat-trigger')));
  return { ...one, attributes, children: children.map((child) => (typeof child === 'string' ? child : comparable(child, within))) };
}

function look(page: Page, selector: string): unknown {
  const made = shape(page.document.querySelector(selector)) as Shape | null;
  return made && JSON.parse(numbered(JSON.stringify(comparable(made))));
}

const PARTS = [
  '.header-primary', '#estimatesListContainer', '#baseComponentsContainer', '#additionalOptionsContainer', '#notesContainer',
  '#baseEstimateSection', '#productInfo', '.col-lg-5', '#addEstimateBtn', '#saveEstimateBtn', '.wd-name-modal',
];
const FIELDS = ['#customerName', '#globalCouponValue', '#shippingCost', '#shippingIncluded'];

function screen(page: Page): Record<string, unknown> {
  const parts = PARTS.map((selector) => [selector, look(page, selector)]);
  const fields = FIELDS.map((selector) => {
    const { value, checked } = page.document.querySelector<HTMLInputElement>(selector)!;
    return [selector, `${value} ${checked}`];
  });
  return { ...Object.fromEntries([...parts, ...fields]), said: page.said.map(numbered), focus: page.document.activeElement?.className };
}

/** 시계를 멈춰 두고 연다. 쓰는 시험은 끝에 `vi.useRealTimers()` 를 부른다. */
export async function openPair(given: PageSetup = {}): Promise<Pair> {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  const setup = { products, categories, notesCategories, ...given };
  const old = await openOldPage(setup);
  // 여러 개 고르기 창은 그 창의 시험이 본다. 두 화면 모두 창 없이 빈 줄을 더한다.
  Object.assign(old.names.WdCalculatorMultiAddPicker, { openNotes: () => false, openOptions: () => false });
  vi.resetModules();
  const fresh = openNewPage(setup);
  const add = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((...args: Listener) => {
    listening.push(args);
    add(...args);
  });
  const state = await import('../../../../frontend/estimate/state');
  await startNew();
  await settle();
  vi.advanceTimersByTime(500); // 화면을 연 뒤 한 번 저절로 셈하는 때를 넘긴다.
  const same = () => {
    expect(screen(fresh)).toEqual(screen(old));
    expect(fresh.document.querySelectorAll('.card[data-estimate-id] [style]')).toHaveLength(0);
    expect(numbered(JSON.stringify(state.getEstimates()))).toBe(numbered(JSON.stringify(old.names.WdCalculatorEstimatesState.getEstimates())));
    expect(numbered(String(state.getEditingEstimateId()))).toBe(numbered(String(old.names.WdCalculatorEditingEstimateId.getEditingEstimateId())));
    expect(state.getDatabaseEstimateId()).toBe(old.names.WdCalculatorCurrentDatabaseEstimateId.getCurrentDatabaseEstimateId());
  };
  const both = async (act: (page: Page) => void) => {
    act(old);
    act(fresh);
    await settle(1);
    vi.advanceTimersByTime(25); // 옛 화면이 이름을 고친 뒤 다시 그리고 모양을 입히는 10ms 를 넘긴다.
    same();
  };
  const open = async (estimates: unknown[], more: object = {}) => {
    const saved = () => JSON.parse(JSON.stringify({ id: 31, customer_name: '홍길동', estimate_data: { estimates, ...more } }));
    old.names.WdCalculatorLoadSavedEstimateToForm.loadEstimateToForm(saved());
    (await import('../../../../frontend/estimate/saved/open')).openSavedEstimate(saved());
    await both(() => undefined);
  };
  same();
  return { old, fresh, state, both, same, open };
}

/** 여러 개 가운데 `index` 번째를 누른다. */
export function press(page: Page, selector: string, index = 0): void {
  const target = page.document.querySelectorAll<HTMLElement>(selector)[index];
  if (!target) throw new Error(`${selector} 의 ${index} 번째가 없습니다`);
  target.click();
}

export function names(estimates: readonly EstimateItem[]): (string | undefined)[] {
  return estimates.map(({ displayName }) => displayName);
}
