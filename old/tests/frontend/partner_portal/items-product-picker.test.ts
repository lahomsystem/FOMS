import { expect, onTestFinished, test, vi } from 'vitest';
import { openProductPicker } from '../../../frontend/partner_portal/items/product-picker';
import type { PickerOptions } from '../../../frontend/partner_portal/items/product-picker';
import { need, textOf, textsOf } from '../support/screen';

const TREE = [
  { label: '붙박이장', groups: [{ label: '여닫이', items: ['아라 여닫이', 'Milano 도어'] }, { label: '미닫이', items: ['슬림 미닫이'] }] },
  { label: '주방', groups: [{ label: '냉장고장', items: ['키큰 냉장고장'] }] },
];
const NOT_LISTED = '목록에 없는 제품';
const CUSTOM_INPUT = '.ppp-custom input';
const PUT = '.ppp-custom .btn';
const SEARCH = '.ppp__search';

const col = (n: number): string => `[data-col="${n}"]`;
const names = (n: number): string[] => textsOf(document, `${col(n)} .ppp-item__name`);
const chosen = (n: number): string[] => textsOf(document, `${col(n)} .is-on .ppp-item__name`);
const level = (): string | null => need(document, '.ppp').getAttribute('data-level');
const isOpen = (): boolean => document.querySelector('.ppp') !== null;
const button = (selector: string): HTMLButtonElement => need<HTMLButtonElement>(document, selector);

function open({ narrow = false, ...options }: Partial<PickerOptions> & { narrow?: boolean } = {}) {
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: narrow && query === '(max-width: 600px)' }));
  const onPick = vi.fn();
  openProductPicker({ tree: TREE, onPick, ...options });
  onTestFinished(() => { escape(); vi.unstubAllGlobals(); });
  return onPick;
}

function escape(): void { document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })); }

function click(n: number, name: string): void {
  const item = Array.from(document.querySelectorAll<HTMLElement>(`${col(n)} .ppp-item`))
    .find((node) => need(node, '.ppp-item__name').textContent === name);
  if (!item) throw new Error(`${n}번째 칸에 '${name}' 이 없습니다.`);
  item.click();
}

function type(selector: string, text: string): void {
  const input = need<HTMLInputElement>(document, selector);
  input.value = text;
  input.dispatchEvent(new Event('input', { bubbles: true }));
}

function enter(selector: string): Event {
  const event = new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true });
  need(document, selector).dispatchEvent(event);
  return event;
}

test('처음 열면 첫 대분류의 첫 중분류가 펼쳐지고 찾기 칸에 커서가 간다', () => {
  open();
  expect(names(1)).toEqual(['붙박이장', '주방', NOT_LISTED]);
  expect(names(2)).toEqual(['여닫이', '미닫이']);
  expect(textsOf(document, `${col(2)} .ppp-item__sub`)).toEqual(['2개', '1개']);
  expect(names(3)).toEqual(['아라 여닫이', 'Milano 도어']);
  expect([chosen(1), chosen(2), chosen(3)]).toEqual([['붙박이장'], ['여닫이'], []]);
  expect(document.activeElement).toBe(need(document, SEARCH));
  expect(document.documentElement.classList.contains('ppp-open')).toBe(true);
});

test('창의 이름과 안내 글이 그대로다', () => {
  open();
  expect(need(document, '.ppp__panel').getAttribute('aria-label')).toBe('제품 선택');
  expect(textOf(document, '.ppp__title')).toBe('제품 선택');
  expect(textOf(document, '.ppp__back')).toBe('‹ 뒤로');
  expect(textOf(document, '.ppp__close')).toBe('×');
  expect(need(document, '.ppp__close').getAttribute('aria-label')).toBe('닫기');
  expect(need(document, SEARCH).getAttribute('placeholder')).toBe('제품 찾기 — 예: 아라, 냉장고, 파우더');
  expect(textOf(document, `${col(1)} .ppp-item--custom .ppp-item__sub`)).toBe('이름 직접 적기');
});

test('대분류와 중분류를 바꿔 제품을 고르면 창이 닫히고 이름을 넘긴다', () => {
  const onPick = open();
  click(2, '미닫이');
  expect(names(3)).toEqual(['슬림 미닫이']);
  click(1, '주방');
  expect([names(2), names(3)]).toEqual([['냉장고장'], ['키큰 냉장고장']]);
  onPick.mockImplementation(() => expect(isOpen()).toBe(false));
  click(3, '키큰 냉장고장');
  expect(onPick.mock.calls).toEqual([['키큰 냉장고장']]);
});

test('이미 적힌 제품이 목록에 있으면 그 자리를 펼쳐 표시한다', () => {
  open({ current: ' 슬림 미닫이 ' });
  expect([chosen(1), chosen(2), chosen(3)]).toEqual([['붙박이장'], ['미닫이'], ['슬림 미닫이']]);
  expect(level()).toBe('3');
});

test('목록에 없는 이름이 적혀 있으면 직접 적는 칸을 그 이름으로 연다', () => {
  open({ current: '드레스룸' });
  expect(level()).toBe('custom');
  expect(chosen(1)).toEqual([NOT_LISTED]);
  expect(need<HTMLInputElement>(document, CUSTOM_INPUT).value).toBe('드레스룸');
  expect(document.activeElement).toBe(need(document, CUSTOM_INPUT));
});

test('목록에 없는 제품은 이름을 적어야 넣을 수 있다', () => {
  const onPick = open();
  click(1, NOT_LISTED);
  expect(textsOf(document, '.ppp-custom p')).toEqual([
    '목록에 없는 제품 — 제품 이름을 적어 주세요.', '사진 꼭 첨부해 주세요! 없으면 안 하셔도 됩니다.', '금액은 명세서를 낼 때 저희가 넣습니다.',
  ]);
  const input = need<HTMLInputElement>(document, CUSTOM_INPUT);
  expect([input.placeholder, input.maxLength, input.getAttribute('aria-label')]).toEqual(['예: 드레스룸 ㄷ자', 100, '목록에 없는 제품 이름']);
  expect(textOf(document, PUT)).toBe('이 이름으로 넣기');
  expect(button(PUT).disabled).toBe(true);
  type(CUSTOM_INPUT, '   ');
  expect(button(PUT).disabled).toBe(true);
  expect(enter(CUSTOM_INPUT).defaultPrevented).toBe(false);
  expect(isOpen()).toBe(true);
  type(CUSTOM_INPUT, ' 신발장 ');
  button(PUT).click();
  expect(onPick.mock.calls).toEqual([['신발장']]);
  expect(isOpen()).toBe(false);
});

test('이름을 적고 엔터를 쳐도 넣는다. 주문 폼은 보내지 않는다', () => {
  const onPick = open({ current: '드레스룸' });
  expect(enter(CUSTOM_INPUT).defaultPrevented).toBe(true);
  expect(onPick.mock.calls).toEqual([['드레스룸']]);
});

test('적던 이름은 다른 대분류를 보고 와도 남아 있다', () => {
  open();
  click(1, NOT_LISTED);
  type(CUSTOM_INPUT, '신발장');
  click(1, '주방');
  expect(document.querySelector(CUSTOM_INPUT)).toBeNull();
  click(1, NOT_LISTED);
  expect(need<HTMLInputElement>(document, CUSTOM_INPUT).value).toBe('신발장');
});

test.each([
  ['띄어쓰기가 달라도', '아라여 닫이', ['아라 여닫이']],
  ['대소문자가 달라도', 'MILANO', ['Milano 도어']],
  ['중분류 이름으로', '미닫이', ['슬림 미닫이']],
  ['대분류 이름으로', '붙박이장', ['아라 여닫이', 'Milano 도어', '슬림 미닫이']],
])('%s 찾는다', (_, words, products) => {
  open();
  type(SEARCH, words);
  expect(level()).toBe('search');
  expect([names(1), names(2), names(3)]).toEqual([[], [], products]);
});

test('찾은 제품은 분류를 함께 보이고, 누르면 그 이름을 넘긴다', () => {
  const onPick = open({ current: '키큰 냉장고장' });
  type(SEARCH, '냉장고');
  expect(textsOf(document, `${col(3)} .ppp-item__sub`)).toEqual(['주방 › 냉장고장']);
  expect(chosen(3)).toEqual(['키큰 냉장고장']);
  click(3, '키큰 냉장고장');
  expect(onPick.mock.calls).toEqual([['키큰 냉장고장']]);
});

test('찾기 칸을 비우면 보던 분류로 돌아온다', () => {
  open({ current: '슬림 미닫이' });
  type(SEARCH, '냉장고');
  type(SEARCH, '  ');
  expect([chosen(1), chosen(2)]).toEqual([['붙박이장'], ['미닫이']]);
});

test('찾는 제품이 없으면 찾던 글을 이름으로 직접 적게 한다', () => {
  open();
  type(SEARCH, ' 신발장 ');
  expect(names(3)).toEqual(['찾는 제품이 없으면 "목록에 없는 제품"']);
  click(3, '찾는 제품이 없으면 "목록에 없는 제품"');
  expect(need<HTMLInputElement>(document, SEARCH).value).toBe('');
  expect(need<HTMLInputElement>(document, CUSTOM_INPUT).value).toBe('신발장');
});

test('단가표 제품만 골라야 하면 직접 적는 길이 없다', () => {
  open({ allowCustom: false, current: '드레스룸', title: '단가표 제품' });
  expect(textOf(document, '.ppp__title')).toBe('단가표 제품');
  expect(names(1)).toEqual(['붙박이장', '주방']);
  expect(chosen(1)).toEqual(['붙박이장']);
  type(SEARCH, '신발장');
  expect(names(3)).toEqual([]);
  expect(textOf(document, col(3))).toBe('찾는 제품이 없습니다.');
});

test('제품 목록이 비었으면 직접 적는 칸만 보인다', () => {
  open({ tree: [] });
  expect(names(1)).toEqual([NOT_LISTED]);
  expect(document.querySelector(CUSTOM_INPUT)).not.toBeNull();
});

test('휴대폰은 한 칸씩 들어가고 뒤로 단추로 나온다', () => {
  open({ narrow: true });
  const back = button('.ppp__back');
  expect([level(), back.hidden]).toEqual(['1', true]);
  expect(document.activeElement).not.toBe(need(document, SEARCH));
  click(1, '붙박이장');
  expect([level(), back.hidden]).toEqual(['2', false]);
  click(2, '미닫이');
  expect(level()).toBe('3');
  type(SEARCH, '아라');
  expect(back.hidden).toBe(true);
  type(SEARCH, '');
  back.click();
  expect(level()).toBe('2');
  back.click();
  expect([level(), back.hidden]).toEqual(['1', true]);
});

test('휴대폰에서 직접 적는 칸을 나오면 첫 대분류가 골라져 있다', () => {
  open({ narrow: true });
  click(1, NOT_LISTED);
  expect(level()).toBe('custom');
  expect(document.activeElement).not.toBe(need(document, CUSTOM_INPUT));
  button('.ppp__back').click();
  expect([level(), chosen(1)]).toEqual(['1', ['붙박이장']]);
});

test('PC 에서는 뒤로 단추가 나오지 않는다', () => {
  open({ current: '슬림 미닫이' });
  expect(button('.ppp__back').hidden).toBe(true);
});

test.each<[string, () => void]>([
  ['× 단추', () => need(document, '.ppp__close').click()],
  ['창 바깥', () => need(document, '.ppp__backdrop').click()],
  ['Esc 키', escape],
])('%s 로 닫으면 아무것도 고르지 않고 누르던 단추로 커서가 돌아간다', (_, shut) => {
  const trigger = document.body.appendChild(document.createElement('button'));
  onTestFinished(() => trigger.remove());
  trigger.focus();
  const onPick = open();
  shut();
  expect(isOpen()).toBe(false);
  expect(document.documentElement.classList.contains('ppp-open')).toBe(false);
  expect(document.activeElement).toBe(trigger);
  expect(onPick).not.toHaveBeenCalled();
});

test('다른 글쇠로는 닫히지 않고, 다시 열어도 창은 하나다', () => {
  open();
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'a' }));
  expect(isOpen()).toBe(true);
  open({ current: '슬림 미닫이' });
  expect(document.querySelectorAll('.ppp')).toHaveLength(1);
  expect(chosen(3)).toEqual(['슬림 미닫이']);
});
