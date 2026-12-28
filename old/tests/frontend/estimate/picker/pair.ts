/** 옛 화면(통째)과 새 화면(입력 칸과 고르기 창을 진짜 모듈로 켬)에 같은 누르기를 시키고 견준다. */
import { expect, vi } from 'vitest';
import type { ChoiceCategory } from '../../../../frontend/estimate/state';
import { PRODUCTS } from '../twin/cases';
import { openNewPage, openOldPage, settle, shape, type OldPage, type Page, type PageSetup } from '../twin/page';

export const ODD = '화장 "대" <A> & \'B\'';

export const OPTIONS: ChoiceCategory[] = [
  { id: 1, name: '화장대', options: [{ id: 1, name: '화장대A', price: 150000 }, { id: 2, name: '거울', price: 0 }, { id: 5, name: '글 값', price: '-3000' }] },
  { id: 2, name: '서랍', options: [{ id: 3, name: '3단', price: 45000.5 }, { id: 4, name: '값 없음' }, { id: 6, name: '', price: 1 }] },
  { id: 3, name: '빈 묶음', options: [] },
  { id: 4, name: '없는 묶음', options: null },
];
export const NOTES: ChoiceCategory[] = [
  { id: 1, name: '설치', options: [{ id: 1, name: '엘리베이터 없음' }, { id: 2, name: ODD }, { id: 3, name: '' }] },
  { id: 2, name: '빈 묶음', options: [] },
  { id: 3, name: '제작', options: [{ id: 4, name: '손잡이 없음' }] },
];

export interface Pair {
  old: OldPage;
  fresh: Page;
  both(act: (page: Page) => void): Promise<void>;
}

/** 앞 시험의 지켜보기가 새 화면에 손대지 않게 본문을 통째로 갈아 끼운다. */
export function dropBody(): void {
  document.body.replaceWith(document.createElement('body'));
}

async function startFresh(): Promise<void> {
  (await import('../../../../frontend/estimate/money/amount-input')).startAmountInputs();
  (await import('../../../../frontend/estimate/picker/category')).startCategoryPicker();
  (await import('../../../../frontend/estimate/picker/multi-add')).startMultiAdd();
  const rows = await import('../../../../frontend/estimate/form/base-rows');
  rows.startBaseRows();
  (await import('../../../../frontend/estimate/form/option-rows')).startAddOptionButton();
  (await import('../../../../frontend/estimate/money/coupon-shipping')).startCouponAndShipping();
  (await import('../../../../frontend/estimate/form/notes')).startNotes();
  await (await import('../../../../frontend/estimate/form/products')).loadProducts();
  rows.ensureBaseRows();
}

/** 고르기 창, 고르기 단추, 고르기 칸의 값, 결과 칸. */
function snapshot(page: Page): unknown {
  const doc = page.document;
  const all = (selector: string) => Array.from(doc.querySelectorAll<HTMLInputElement>(selector));
  const text = (selector: string) => doc.querySelector(selector)?.textContent?.replace(/\s+/g, ' ').trim();
  return {
    panels: ['.wd-cat-backdrop', '.wd-cat-panel', '.wd-madd-backdrop', '.wd-madd-panel'].map((selector) => shape(doc.querySelector(selector))),
    count: all('.wd-cat-panel, .wd-madd-panel').length,
    body: doc.body.className.split(/\s+/).filter((name) => name.startsWith('wd-')).sort(),
    triggers: all('.wd-cat-trigger').map((trigger) => shape(trigger)),
    selects: all('select').map((select) => [select.value, select.classList.contains('wd-cat-src'), select.getAttribute('data-wd-cat-enhanced')]),
    rows: all('.additional-option-item input').map((input) => input.value),
    notes: all('.note-item input, .note-item textarea').map((input) => input.value),
    results: ['#finalPrice', '#totalPrice', '#additionalOptionsDetail', '#notesDisplay'].map(text),
    notesShown: doc.querySelector<HTMLElement>('#notesDisplaySection')?.style.display === 'block',
    focus: [doc.activeElement?.tagName, doc.activeElement?.className],
  };
}

export async function turn(ms = 0): Promise<void> {
  await vi.advanceTimersByTimeAsync(ms);
  await settle(2);
}

export async function openPair(setup: PageSetup = {}, prepare: (page: Page) => void = () => {}): Promise<Pair> {
  const full = { products: PRODUCTS.filter((product) => !!product), categories: OPTIONS, notesCategories: NOTES, ...setup };
  const old = await openOldPage(full);
  const fresh = openNewPage(full);
  prepare(old);
  prepare(fresh);
  await startFresh();
  const pair: Pair = {
    old,
    fresh,
    async both(act) {
      act(old);
      act(fresh);
      await turn();
      expect(snapshot(fresh)).toEqual(snapshot(old));
    },
  };
  // 켜고 나서 한 번 더 셈하는 시계를 먼저 흘려보낸다.
  await turn(600);
  await pair.both(() => {});
  return pair;
}

export function all<T extends HTMLElement = HTMLElement>(page: Page, selector: string): T[] {
  return Array.from(page.document.querySelectorAll<T>(selector));
}

/** `index` 번째를 누른다. */
export function press(selector: string, index = 0): (page: Page) => void {
  return (page) => {
    const target = all(page, selector)[index];
    if (!target) throw new Error(`${selector} 의 ${index}번째가 없습니다`);
    target.click();
  };
}

export function escape(page: Page): void {
  page.document.dispatchEvent(new (page.window as any).KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
}
