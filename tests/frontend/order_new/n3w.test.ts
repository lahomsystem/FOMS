/** 제품 줄 접기 스크립트를 옛것과 새것으로 같은 화면에서 돌려 견준다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import oldScript from '../../../static/js/foms/product-item.js?raw';
import { nextTurn } from '../support/turn';

type Kind = 'old' | 'new';
type Shot = (name: string) => void;
type Api = Record<'init' | 'enhance' | 'showAutosave' | 'initWizardProducts', (given?: unknown) => void>;
type Step = (shot: Shot, swap: (html: string) => Promise<void>) => Promise<void>;

const api = () => Reflect.get(window, 'fomsProductItem') as Api;
const one = <T extends Element = HTMLElement>(selector: string, at = 0) => document.querySelectorAll<T & Element>(selector)[at]!;
const click = (selector: string, at = 0) => { one(selector, at).dispatchEvent(new Event('click', { bubbles: true, cancelable: true })); };
const type = (selector: string, value: string, at = 0) => {
  const el = one<HTMLInputElement>(selector, at);
  el.value = value;
  el.dispatchEvent(new Event('input', { bubbles: true }));
};
const tell = (name: string, detail?: unknown) => { document.dispatchEvent(new CustomEvent(name, { detail })); };

function watchListeners(): () => void {
  const bound: [string, EventListenerOrEventListenerObject][] = [];
  const real = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((kind: string, heard: EventListenerOrEventListenerObject) => {
    bound.push([kind, heard]);
    real(kind, heard);
  });
  return () => { for (const [kind, heard] of bound) document.removeEventListener(kind, heard); };
}

async function run(kind: Kind, html: string, step: Step, page: Record<string, unknown> = {}) {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  Reflect.deleteProperty(window, 'fomsProductItem');
  Reflect.deleteProperty(window, 'erpFormatDepositDisplay');
  Reflect.deleteProperty(window, 'fomsHub');
  for (const [name, value] of Object.entries(page)) Reflect.set(window, name, value);
  document.body.innerHTML = html;
  const unbind = watchListeners();
  vi.resetModules();
  const start = kind === 'old'
    ? () => { new Function(oldScript)(); }
    : (await import('../../../frontend/order_new/add/product-rows')).startProductItem;
  start();
  const seen: unknown[] = [];
  const shot: Shot = (name) => {
    seen.push({
      name,
      html: document.body.innerHTML,
      values: [...document.querySelectorAll('input')].map((input) => input.value),
      api: Object.keys(api()).sort(),
    });
  };
  await step(shot, async (next) => { document.body.innerHTML = next; start(); await nextTurn(); });
  unbind();
  vi.restoreAllMocks();
  vi.useRealTimers();
  return seen as { name: string; html: string }[];
}

async function same(html: string, step: Step, page?: Record<string, unknown>) {
  const old = await run('old', html, step, page);
  const fresh = await run('new', html, step, page);
  expect(fresh).toEqual(old);
  return fresh;
}

const field = (name: string, value = '') => `<input data-erp="${name}" value="${value}">`;
const size = (w: string, d: string, h: string) =>
  `<div class="erp-spec-row">${field('spec_width', w)}${field('spec_depth', d)}${field('spec_height', h)}</div>`;
const remove = '<button type="button" class="erp-remove-item-btn">x</button>';
const itemRow = (head: string, cells: string) => `<div class="erp-item-row">${head}<div class="row">${cells}</div><div class="col-12">c</div><p>p</p></div>`;
const plainHead = `<div class="d-flex justify-content-between"><span class="erp-item-title">항목</span>${remove}</div>`;

const EDIT = `<div id="erp-items">
${itemRow(plainHead, field('product_name', ' 붙박이장 ') + size('1200', '', '2300') + size('', '', '') + size('900', '600', '2100') + field('price', '150,000') + field('color', 'w'))}
${itemRow(`<div class="foms-product-item__head">${remove}</div>`, field('product_name') + field('spec', ' 1200  x  600 ') + field('price', '30000원'))}
${itemRow('<div class="d-flex justify-content-between"></div>', field('product_name') + field('price', 'abc'))}
<div class="erp-item-row"><div class="row">${field('price', '')}</div></div>
</div>`;

const card = (n: number, name: string) => `<div class="foms-product-item foms-wizard__product-card" data-product-index="${n}">
<div class="foms-product-item__head" data-foms-product-toggle>
<span data-foms-product-title>제품 ${n + 1}</span><button data-foms-product-remove>x</button><button class="foms-product-item__expand">?</button></div>
<p data-foms-product-summary></p>
<input data-product-field="product_name" value="${name}">
<div data-spec-row><input data-product-field="spec_width" value="5700,4512"><input data-product-field="spec_depth" value=""><input data-product-field="spec_height" value="2300"></div>
<div data-spec-row><input data-product-field="spec_width" value=""></div>
<div data-spec-row><input data-product-field="spec_width" value="100"></div>
<input data-product-field="price" value="12000"></div>`;
const WIZARD = `<div id="box">${card(0, '거실장')}${card(1, '')}${card(2, ' 신발장 ')}</div>`;

const editSteps: Step = async (shot, swap) => {
  const all: boolean[] = [];
  const heard = () => { all.push(true); };
  document.body.addEventListener('click', heard);
  api().init();
  await nextTurn();
  shot('처음');
  click('.foms-product-item__head', 1);
  click('.foms-product-item__head', 0);
  shot('머리 누름');
  click('.foms-product-item__expand', 2);
  click('.erp-remove-item-btn', 0);
  shot('펼침 단추 · 삭제 단추');
  for (const key of ['Enter', ' ', 'a']) {
    const event = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true });
    one('.foms-product-item__head', 1).dispatchEvent(event);
    shot(`자판 ${key} ${event.defaultPrevented}`);
  }
  shot(`바깥까지 온 누름 ${all.length}`);
  document.body.removeEventListener('click', heard);
  type('[data-erp="product_name"]', '새 이름');
  shot('이름');
  for (const name of ['spec', 'spec_width', 'spec_depth', 'spec_height', 'price', 'color']) {
    const row = name === 'spec' ? 1 : 0;
    const input = one<HTMLInputElement>('.erp-item-row', row).querySelector<HTMLInputElement>(`[data-erp="${name}"]`)!;
    one('.erp-item-row', row).querySelector('.foms-product-item__summary')!.textContent = '바뀌기 전';
    input.value = '777';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    shot(`칸 ${name}`);
  }
  one('#erp-items').dispatchEvent(new Event('input', { bubbles: true }));
  tell('foms-inline-saved', { itemIndex: 1 });
  tell('foms-inline-saved', { itemIndex: 9 });
  tell('foms-inline-saved', {});
  tell('foms-inline-saved');
  shot('저장 표시');
  vi.advanceTimersByTime(2199);
  shot('거의');
  vi.advanceTimersByTime(1);
  shot('지움');
  one('#erp-items').insertAdjacentHTML('beforeend', itemRow(plainHead, field('product_name', '더한 것')));
  await nextTurn();
  shot('줄 더함');
  api().init(document);
  api().enhance();
  await nextTurn();
  shot('다시 붙임');
  await swap(EDIT);
  api().init(document.body);
  tell('foms-inline-saved', { itemIndex: 0 });
  click('.foms-product-item__head', 0);
  shot('화면 갈아 끼움');
};

const wizardSteps: Step = async (shot, swap) => {
  document.dispatchEvent(new Event('DOMContentLoaded'));
  shot('처음');
  click('[data-foms-product-toggle]', 1);
  click('[data-foms-product-toggle]', 0);
  shot('접고 펴기');
  click('[data-foms-product-remove]', 1);
  shot('삭제 단추');
  type('[data-product-field="product_name"]', '새 이름', 1);
  type('[data-product-field="product_name"]', '', 2);
  type('[data-product-field="price"]', '5원', 0);
  shot('적기');
  api().initWizardProducts(one('#box'));
  api().initWizardProducts();
  click('[data-foms-product-toggle]', 1);
  shot('다시 붙여도 한 번');
  one('#box').insertAdjacentHTML('beforeend', card(3, ''));
  tell('foms:wizard-product-added', {});
  tell('foms:wizard-product-added');
  tell('foms:wizard-product-added', { row: one('[data-product-index="3"]') });
  shot('카드 더함');
  await swap(WIZARD);
  one('#box').insertAdjacentHTML('beforeend', card(3, '뒤'));
  tell('foms:wizard-product-added', { row: one('[data-product-index="3"]') });
  click('[data-foms-product-toggle]', 0);
  shot('화면 갈아 끼움');
};

afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); });

describe('제품 줄 접기', () => {
  it('주문 수정 화면의 줄이 같다', async () => {
    const seen = await same(EDIT, editSteps);
    expect(seen[0]!.html).toContain('1200×2300 / 900×600×2100 · 150,000원');
  });

  it('주문 화면이 내놓은 금액 꼴을 쓴다', async () => {
    const seen = await same(EDIT, editSteps, { erpFormatDepositDisplay: (n: number) => `금액 ${n}` });
    expect(seen[0]!.html).toContain('금액 150000');
  });

  it('마법사 카드가 같다', async () => {
    const seen = await same(WIZARD, wizardSteps);
    expect(seen[1]!.html).toContain('5700,4512×2300 / 100 · 12,000원');
  });

  it('줄 목록이 없는 화면에서는 아무 일도 없다', async () => {
    await same('<p>x</p>', async (shot) => { api().init(); api().enhance(); api().showAutosave(); shot('없음'); });
  });
});
