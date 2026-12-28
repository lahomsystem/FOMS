/** 옛 화면과 새 화면을 나란히 켜고, 같은 손놀림을 한 뒤 화면 전체를 견준다. */
import { afterEach, beforeEach, expect, vi } from 'vitest';
import type { Product } from '../../../../frontend/estimate/base/types';
import { PRODUCTS } from './cases';
import { openNewPage, openOldPage, type Page, type PageSetup, settle, shape } from './page';

export const products = PRODUCTS.filter((one): one is Product => Boolean(one));
export const closet = String(products.find((one) => one.name === '시험 옷방')!.id);
export const perMeter = String(products.find((one) => one.pricing_type === '1m')!.id);
const SAVED = [{ id: 11, customer_name: '홍길동', created_at: '2026-12-01T03:00:00', estimate_data: { estimates: [{ id: 'est_1', productId: Number(closet), productName: '시험 옷방', widthMm: 2400, basePrice: 100, totalPrice: 100, options: [] }], totalPrice: 100 } }];
const NOTES = [{ name: '설치', options: [{ name: '엘리베이터 없음' }] }];
const OPTIONS = [{ name: '화장대', options: [{ name: '화장대A', price: 150000 }, { name: '화장대B', price: 87000 }] }];

export async function wait(ms: number): Promise<void> {
  for (let left = ms; left > 0; left -= 50) {
    vi.advanceTimersByTime(50);
    await settle(1);
  }
  await settle();
}

/** 화면 크기를 바꾼다. */
export function resize(page: Page, width: number, height: number): void {
  (page.window as any).happyDOM.setViewport({ width, height });
}

/** 두 화면 모두 진짜로 쓰는 차례 그대로 켠다. */
export async function openPair(more: PageSetup = {}): Promise<{ old: Page; fresh: Page }> {
  const setup: PageSetup = {
    products, categories: OPTIONS, notesCategories: NOTES, after: ['tablet-skin', 'mobile-enhance'],
    answer: ({ url }) => (url.includes('search-estimates') ? { json: { success: true, estimates: SAVED } } : null), ...more,
  };
  const old = await openOldPage(setup);
  const fresh = openNewPage(setup);
  await import('../../../../frontend/estimate/main');
  await wait(600);
  return { old, fresh };
}

/** 정해진 모양은 새 화면에서 클래스로 준다. 숨겼는지는 어느 쪽이든 견준다. 때마다 다른 번호는 지운다. */
function look(page: Page): string[] {
  // 옛 화면의 '더 보기 · 접기' 자리는 늘 숨어 있어 누를 수 없다. 새 화면에는 없다.
  page.document.querySelectorAll('#savedEstimatesCollapseBar, #savedEstimatesMoreWrap').forEach((node) => node.remove());
  const text = JSON.stringify(shape(page.document.body), null, 1)
    .replace(/data-option-id=[^"]+/g, 'data-option-id=').replace(/est_\d+_\w+/g, 'est_새것').replace(/ (invisible|text-nowrap|quote-redrawn)/g, '')
    .replace(/"style=[^"]*?display: ?none[^"]*"/g, '"숨김"').replace(/"data-started=true"/g, '"style="');
  return [...text.split('\n').filter((line) => !/^ *("style=.*|"attributes": \[|"attributes": \[\],?|\],?|"data-(categories|notes-categories)=.*)$/.test(line)).map((line) => line.replace(/,$/, '')), ...page.said];
}

/** 옛 태블릿 화면은 붙이기 전의 칸에서 방식을 고른다. 브라우저는 고른 대로 보이는데 happy-dom 은 앞의 것을 보인다. */
function showChosenModes({ document }: Page): void {
  const rows = document.querySelectorAll<HTMLElement>('#baseComponentsContainer .base-component-row');
  document.querySelectorAll<HTMLSelectElement>('.wdc2-modesel__select').forEach((select, i) => {
    select.value = rows[i]!.dataset.mode || 'select';
  });
}

export async function both({ old, fresh }: { old: Page; fresh: Page }, act: (page: Page) => void, ms = 700): Promise<void> {
  act(old);
  act(fresh);
  await wait(ms);
  showChosenModes(old);
  expect(look(fresh)).toEqual(look(old));
}

export function press(page: Page, selector: string, index = 0): void {
  const target = page.document.querySelectorAll<HTMLElement>(selector)[index];
  if (!target) throw new Error(`${selector} ${index}번째가 없습니다`);
  target.click();
}

export function say(page: Page, selector: string, name: string, key = ''): void {
  const event = new (page.window as any).Event(name, { bubbles: true, cancelable: true });
  Object.assign(event, { key });
  page.document.querySelector(selector)!.dispatchEvent(event);
}

/** 시험 파일마다 맨 위에서 한 번 부른다. */
export function useFreshPages(): void {
  beforeEach(() => {
    vi.resetModules();
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  });
  afterEach(() => {
    (window as any).happyDOM.setViewport({ width: 1024, height: 768 });
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });
}
