import { beforeEach, expect, onTestFinished, test, vi } from 'vitest';
import cardTemplate from '../../../templates/partner_portal/partials/item_card.html?raw';
import { collectItems, initItems } from '../../../frontend/partner_portal/items/items';
import type { ItemsChanged } from '../../../frontend/partner_portal/items/items';
import { filesOf } from '../../../frontend/partner_portal/upload/photos';
import { need, plainHtml, textsOf } from '../support/screen';

const readOptions = vi.hoisted(() => vi.fn());
vi.mock('../../../frontend/partner_portal/items/options', () => ({ readOptions }));
vi.mock('../../../frontend/partner_portal/upload/photos', () => ({ filesOf: vi.fn() }));

const ADD_ITEM = '[data-pp-add-item]';
const ADD_SPEC = '[data-pp-add-spec]';
const REMOVE_ITEM = '[data-pp-remove-item]';
const REMOVE_SPEC = '[data-pp-remove-spec]';
const WIDTH = '[data-s="spec_width"]';

const INNER_IF = /\{% if (?:(?!\{% (?:if|endif))[\s\S])*?\{% endif %\}/g;

/** 매크로 하나를 고치는 화면의 모습으로 만든다. 갈래마다 첫째 것을 고르고, 규격 줄은 템플릿에서처럼 비워 둔다. */
function macroHtml(name: string): string {
  const start = cardTemplate.indexOf('%}', cardTemplate.indexOf(`{% macro ${name}(`)) + 2;
  let html = cardTemplate.slice(start, cardTemplate.indexOf('{% endmacro', start));
  while (html.search(INNER_IF) >= 0) {
    html = html.replace(INNER_IF, (branch) => branch.replace(/\{% (?:else|elif|endif)[\s\S]*/, '').replace(/^\{%.*?%\}/, ''));
  }
  return plainHtml(html.replace(/\{\{ photo_zone\(.*?\}\}/, '<div data-pp-photo-zone="item"></div>'));
}

const SPEC = macroHtml('pp_spec');
const CARD = macroHtml('pp_item').replace(' data-pp-uid=""', '');

interface Given { name?: string; specs?: number; uid?: string }

/** 서버가 그려 둔 카드. */
function drawn({ name = '', specs = 1, uid }: Given): HTMLElement {
  const holder = document.createElement('div');
  holder.innerHTML = CARD;
  need(holder, '[data-pp-specs]').innerHTML = SPEC.repeat(specs);
  need<HTMLInputElement>(holder, '[data-k="product_name"]').value = name;
  const card = need(holder, '.pp-item');
  if (uid) card.setAttribute('data-pp-uid', uid);
  return card;
}

function open(given: Given[] = []) {
  const page = document.createElement('main');
  page.innerHTML = `<button data-pp-add-item>+ 항목</button><div data-pp-items></div><button data-pp-add-item>제품 항목 더하기</button>
    <template id="ppItemRow">${CARD}</template><template id="ppSpecRow">${SPEC}</template>`;
  const items = need(page, '[data-pp-items]');
  items.append(...given.map(drawn));
  document.body.append(page);
  onTestFinished(() => { page.remove(); });
  const changes: (HTMLElement | null)[] = [];
  items.addEventListener('pp:items-changed', (event) => changes.push((event as CustomEvent<ItemsChanged>).detail.added));
  initItems(items, page.querySelectorAll(ADD_ITEM));
  const cards = () => Array.from(items.querySelectorAll<HTMLElement>('.pp-item'));
  return { page, items, changes, cards };
}

function click(root: ParentNode, selector: string, times = 1): void {
  for (let i = 0; i < times; i += 1) need(root, selector).click();
}

const itemNumbers = (root: ParentNode): string[] => textsOf(root, '[data-pp-item-no]');
const specNumbers = (root: ParentNode): string[] => textsOf(root, '[data-pp-spec-no]');
const hidden = (root: ParentNode, selector: string): boolean[] => Array.from(root.querySelectorAll(selector), (node) => node.hasAttribute('hidden'));

function paste(root: ParentNode, selector: string, text: string): Event {
  const event = Object.assign(new Event('paste', { bubbles: true, cancelable: true }), { clipboardData: { getData: () => text } });
  need(root, selector).dispatchEvent(event);
  return event;
}

function sizes(root: ParentNode): string[] {
  return Array.from(root.querySelectorAll<HTMLInputElement>('[data-s]'), (input) => input.value);
}

beforeEach(() => {
  readOptions.mockReset().mockReturnValue(null);
  vi.mocked(filesOf).mockReset().mockReturnValue([]);
});

test('새 주문은 규격 한 줄이 든 빈 항목 하나로 시작하고, 하나뿐일 때는 빼기 단추가 없다', () => {
  const { items, changes, cards } = open();
  expect(itemNumbers(items)).toEqual(['항목 1']);
  expect(specNumbers(items)).toEqual(['규격 1']);
  expect([hidden(items, REMOVE_ITEM), hidden(items, REMOVE_SPEC)]).toEqual([[true], [true]]);
  expect(changes).toEqual(cards());
});

test('서버가 그린 카드가 있으면 새 카드를 더하지 않고 번호와 빼기 단추만 맞춘다', () => {
  const { items, changes } = open([{ name: '붙박이장', specs: 2 }, { name: '신발장' }]);
  expect(itemNumbers(items)).toEqual(['항목 1', '항목 2']);
  expect(specNumbers(items)).toEqual(['규격 1', '규격 2', '규격 1']);
  expect(hidden(items, REMOVE_ITEM)).toEqual([false, false]);
  expect(hidden(items, REMOVE_SPEC)).toEqual([false, false, true]);
  expect(changes).toEqual([null]);
});

test('두 더하기 단추 모두 항목을 끝에 더하고, 더한 카드를 알린다', () => {
  const { page, items, changes, cards } = open();
  page.querySelectorAll<HTMLElement>(ADD_ITEM).forEach((button) => button.click());
  expect(itemNumbers(items)).toEqual(['항목 1', '항목 2', '항목 3']);
  expect(changes).toEqual(cards());
  expect(hidden(items, REMOVE_ITEM)).toEqual([false, false, false]);
});

test('항목은 30개까지만 더한다', () => {
  const { page, changes, cards } = open();
  click(page, ADD_ITEM, 35);
  expect(cards()).toHaveLength(30);
  expect(changes).toHaveLength(30);
});

test('항목을 빼면 번호를 다시 매기고, 마지막 하나는 빼지 않는다', () => {
  const { items, changes, cards } = open([{ name: '붙박이장' }, { name: '신발장' }]);
  click(items, REMOVE_ITEM);
  expect(itemNumbers(items)).toEqual(['항목 1']);
  expect(collectItems(items).items.map((item) => item.product_name)).toEqual(['신발장']);
  expect(changes).toEqual([null, null]);
  click(items, REMOVE_ITEM);
  expect(cards()).toHaveLength(1);
});

test('규격 줄은 그 항목에만 20줄까지 더하고, 다 차면 단추를 누를 수 없다', () => {
  const { items, cards } = open([{}, {}]);
  const [first, second] = cards();
  click(first!, ADD_SPEC, 25);
  expect(specNumbers(first!)).toHaveLength(20);
  expect(specNumbers(first!)[19]).toBe('규격 20');
  expect(need<HTMLButtonElement>(first!, ADD_SPEC).disabled).toBe(true);
  expect(specNumbers(second!)).toEqual(['규격 1']);
  click(items, REMOVE_SPEC);
  expect(need<HTMLButtonElement>(first!, ADD_SPEC).disabled).toBe(false);
});

test('누른 규격 줄을 빼고, 마지막 한 줄은 빼지 않는다', () => {
  const { items } = open([{ specs: 2 }]);
  items.querySelectorAll<HTMLInputElement>(WIDTH).forEach((input, i) => { input.value = String(i); });
  click(items, REMOVE_SPEC);
  expect(specNumbers(items)).toEqual(['규격 1']);
  expect(need<HTMLInputElement>(items, WIDTH).value).toBe('1');
  click(items, REMOVE_SPEC);
  expect(specNumbers(items)).toEqual(['규격 1']);
});

test.each([
  ['2400*600*2300', ['2400', '600', '2300']],
  [' 2400 × 600 ', ['2400', '600', '높이']],
  ['5700(2402+1864+1434)*600*2300*9', ['5700(2402+1864+1434)', '600', '2300']],
  ['2400**2300', ['2400', '깊이', '2300']],
])("가로 칸에 '%s' 를 붙여넣으면 같은 줄에 나눠 넣는다", (text, expected) => {
  const { items } = open([{ specs: 2 }]);
  need<HTMLInputElement>(items, '[data-s="spec_depth"]').value = '깊이';
  need<HTMLInputElement>(items, '[data-s="spec_height"]').value = '높이';
  expect(paste(items, WIDTH, text).defaultPrevented).toBe(true);
  expect(sizes(items)).toEqual([...expected, '', '', '']);
});

test.each([[WIDTH, '2400'], [WIDTH, '*600'], [WIDTH, ''], ['[data-s="spec_depth"]', '2400*600']])(
  "%s 칸에 붙여넣은 '%s' 는 나누지 않고 브라우저에 맡긴다", (selector, text) => {
    const { items } = open();
    expect(paste(items, selector, text).defaultPrevented).toBe(false);
    expect(sizes(items)).toEqual(['', '', '']);
  });

test('적힌 값은 앞뒤 빈칸을 떼어 모으고, 서버가 준 번호를 돌려보낸다', () => {
  const { items } = open([{ name: ' 붙박이장 ', specs: 2, uid: 'u1' }, { name: '신발장' }]);
  need<HTMLInputElement>(items, WIDTH).value = ' 2400 ';
  need<HTMLTextAreaElement>(items, '[data-k="extra_input"]').value = ' 문 앞 \n 콘센트 ';
  const empty = { spec_width: '', spec_depth: '', spec_height: '' };
  expect(collectItems(items).items).toEqual([
    { spec_rows: [{ ...empty, spec_width: '2400' }, empty], uid: 'u1', product_name: '붙박이장', extra_input: '문 앞 \n 콘센트' },
    { spec_rows: [empty], product_name: '신발장', extra_input: '' },
  ]);
});

test('고른 옵션이 있는 항목에만 options 를 싣는다', () => {
  const { items, cards } = open([{ name: '붙박이장' }, { name: '신발장' }]);
  const options = { state: 'none', lines: [], customs: [] };
  readOptions.mockImplementation((card: Element) => (card === cards()[1] ? options : null));
  const [first, second] = collectItems(items).items;
  expect(first).not.toHaveProperty('options');
  expect(second!.options).toBe(options);
});

test('이름 없는 항목은 빼고, 사진은 남은 항목의 차례에 붙인다', () => {
  const { items, cards } = open([{ name: ' ' }, { name: '붙박이장' }, { name: '신발장' }]);
  const photo = new File(['사진'], '실측.jpg');
  const zones = cards().map((card) => need(card, '[data-pp-photo-zone="item"]'));
  vi.mocked(filesOf).mockImplementation((zone) => (zone === zones[0] ? [photo, photo] : zone === zones[2] ? [photo] : []));
  const { items: sent, photoJobs, orphanPhotos } = collectItems(items);
  expect(sent.map((item) => item.product_name)).toEqual(['붙박이장', '신발장']);
  expect(photoJobs).toEqual([{ index: 1, files: [photo] }]);
  expect(orphanPhotos).toBe(2);
});

test('제품 항목 자리가 없는 화면에서는 아무 일도 하지 않는다', () => {
  expect(() => initItems(null, [])).not.toThrow();
});
