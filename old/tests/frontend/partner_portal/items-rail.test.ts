import { afterEach, expect, onTestFinished, test, vi } from 'vitest';
import railTemplate from '../../../templates/partner_portal/partials/items_rail.html?raw';
import { bindRail } from '../../../frontend/partner_portal/items/rail';
import { need, plainHtml, textOf, textsOf } from '../support/screen';

const LIST = '[data-pp-rail-list]';
const NEXT = '[data-pp-rail-next]';
const PREV = '[data-pp-rail-prev]';
const SEARCH = '[data-pp-rail-search]';
const HIDDEN = 'erp-item-row--md-hidden';

type Card = [name: string, ...specs: string[]];

function cardOf([name, ...specs]: Card): HTMLElement {
  const card = document.createElement('div');
  card.className = 'pp-item';
  card.innerHTML = `<input data-k="product_name">${specs.map((spec) => {
    const [w, d, h] = spec.split(',');
    return `<div class="pp-spec"><input data-s="spec_width" value="${w}"><input data-s="spec_depth" value="${d}"><input data-s="spec_height" value="${h}"></div>`;
  }).join('')}`;
  need<HTMLInputElement>(card, 'input').value = name;
  return card;
}

const TWO: Card[] = [['붙박이장', '2400,600,2300', '900,,'], ['Shoe 신발장', ',,']];

function open(given: Card[] = TWO, wide = true) {
  const media = Object.assign(new EventTarget(), { matches: wide });
  vi.stubGlobal('matchMedia', (query: string) => (query === '(min-width: 768px)' ? media : { matches: false }));
  const page = document.createElement('div');
  page.innerHTML = plainHtml(railTemplate);
  const items = need(page, '[data-pp-items]');
  items.append(...given.map(cardOf));
  document.body.append(page);
  // 글쇠는 문서에서 듣는다. 좁은 화면으로 두면 앞 시험의 목록이 다음 시험의 글쇠에 끼어들지 않는다.
  onTestFinished(() => { page.remove(); media.matches = false; });
  bindRail();
  /** 화면을 넓히거나 좁힌다. */
  const resize = (matches: boolean): void => { media.matches = matches; media.dispatchEvent(new Event('change')); };
  const change = (added: Element | null): void => { items.dispatchEvent(new CustomEvent('pp:items-changed', { detail: { added } })); };
  return { page, items, resize, change };
}

afterEach(() => { vi.unstubAllGlobals(); });

/** 펼쳐진 카드의 차례. */
const shown = (page: ParentNode): number[] => Array.from(page.querySelectorAll('.pp-item'))
  .flatMap((card, i) => (card.classList.contains(HIDDEN) ? [] : [i]));
const position = (page: ParentNode): string => textOf(page, '[data-pp-rail-pos]');
const names = (page: ParentNode): string[] => textsOf(page, `${LIST} .rail-item__name`);
const click = (page: ParentNode, selector: string): void => need(page, selector).click();

function type(page: ParentNode, selector: string, text: string): void {
  const input = need<HTMLInputElement>(page, selector);
  input.value = text;
  input.dispatchEvent(new Event('input', { bubbles: true }));
}

function key(name: string, ctrlKey = true): KeyboardEvent {
  const event = new KeyboardEvent('keydown', { key: name, ctrlKey, cancelable: true });
  document.dispatchEvent(event);
  return event;
}

test('항목마다 번호 · 제품명 · 첫 규격을 한 줄로 보이고, 첫 항목만 펼친다', () => {
  const { page } = open([...TWO, ['', '700,,2000']]);
  expect(textsOf(page, `${LIST} .rail-item__index`)).toEqual(['1', '2', '3']);
  expect(names(page)).toEqual(['붙박이장', 'Shoe 신발장', '미입력']);
  expect(textsOf(page, `${LIST} .rail-item__spec`)).toEqual(['2400×600×2300', '', '700×2000']);
  expect(Array.from(page.querySelectorAll(`${LIST} > *`), (row) => [row.className, row.getAttribute('role'), row.getAttribute('aria-selected')])).toEqual([
    ['rail-item is-selected', 'option', 'true'], ['rail-item', 'option', 'false'], ['rail-item rail-item--ghost', 'option', 'false'],
  ]);
  expect(textOf(page, '[data-pp-rail-count]')).toBe('3');
  expect([position(page), shown(page)]).toEqual(['1 / 3', [0]]);
});

test('목록의 줄을 누르면 그 항목을 펼친다', () => {
  const { page } = open();
  click(page, `${LIST} .rail-item:nth-child(2)`);
  expect([position(page), shown(page)]).toEqual(['2 / 2', [1]]);
});

test('이전 · 다음 단추는 처음과 끝에서 멈춘다', () => {
  const { page } = open();
  click(page, PREV);
  expect(shown(page)).toEqual([0]);
  click(page, NEXT);
  click(page, NEXT);
  expect(shown(page)).toEqual([1]);
  click(page, PREV);
  expect(shown(page)).toEqual([0]);
});

test('Ctrl 과 위 · 아래 화살표로 옮기고, 다른 글쇠는 건드리지 않는다', () => {
  const { page } = open();
  expect(key('ArrowDown').defaultPrevented).toBe(true);
  expect(shown(page)).toEqual([1]);
  key('ArrowUp');
  expect(shown(page)).toEqual([0]);
  expect([key('ArrowDown', false), key('Enter')].map((event) => event.defaultPrevented)).toEqual([false, false]);
  expect(shown(page)).toEqual([0]);
});

test('휴대폰에서는 카드를 모두 보이고 글쇠로 옮기지 않는다. 화면이 넓어지면 하나만 펼친다', () => {
  const { page, resize } = open(TWO, false);
  expect(shown(page)).toEqual([0, 1]);
  expect(key('ArrowDown').defaultPrevented).toBe(false);
  resize(true);
  expect(shown(page)).toEqual([0]);
  resize(false);
  expect(shown(page)).toEqual([0, 1]);
});

test('제품명으로 찾으면 맞지 않는 줄만 감추고, 대문자와 소문자를 가리지 않는다', () => {
  const { page } = open();
  const filtered = () => textsOf(page, `${LIST} .is-filtered-out .rail-item__name`);
  type(page, SEARCH, ' SHOE ');
  expect(filtered()).toEqual(['붙박이장']);
  type(page, SEARCH, '');
  expect(filtered()).toEqual([]);
});

test('제품명이나 규격을 고치면 목록도 바로 바뀐다', () => {
  const { page } = open();
  type(page, '[data-k="product_name"]', ' <b>옷장</b> ');
  type(page, '[data-s="spec_depth"]', '');
  expect(names(page)[0]).toBe('<b>옷장</b>');
  expect(textsOf(page, `${LIST} .rail-item__spec`)[0]).toBe('2400×2300');
});

test('항목을 더하면 그 항목을 펼치고, 빼면 같은 자리의 항목을 펼친다', () => {
  const { page, items, change } = open();
  const added = items.appendChild(cardOf(['신발장', ',,']));
  change(added);
  expect([position(page), shown(page)]).toEqual(['3 / 3', [2]]);
  added.remove();
  change(null);
  expect([position(page), shown(page)]).toEqual(['2 / 2', [1]]);
});

test('전체 항목 요약은 모든 규격을 한 줄씩 보여 준다', () => {
  const alert = vi.fn();
  vi.stubGlobal('alert', alert);
  const { page } = open([...TWO, ['']]);
  click(page, '[data-pp-rail-summary]');
  expect(alert).toHaveBeenCalledExactlyOnceWith('1. 붙박이장  2400 × 600 × 2300 / 900 × - × -\n2. Shoe 신발장  - × - × -\n3. 미입력');
});

test('항목이 하나도 없으면 없다고 알린다', () => {
  const alert = vi.fn();
  vi.stubGlobal('alert', alert);
  const { page } = open([]);
  expect(position(page)).toBe('0 / 0');
  click(page, '[data-pp-rail-summary]');
  expect(alert).toHaveBeenCalledExactlyOnceWith('제품 항목이 없습니다.');
});
