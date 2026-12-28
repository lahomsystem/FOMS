import { expect, onTestFinished, test, vi } from 'vitest';
import { bindOptions, readOptions } from '../../../frontend/partner_portal/items/options';
import { need, textOf, textsOf } from '../support/screen';

interface Choice { key: string; label: string; meta: string; payload: object }
interface Asked {
  title: string; groups: { label: string; items: Choice[] }[]; selectedKeys: string[];
  onConfirm: (payloads: (object | null)[] | null) => void;
}

const CATALOG = [
  { label: '조명', items: [{ key: 'L1', name: '간접 조명', unit: 'm' }, { key: 'L2', name: '센서등' }] },
  { label: '거울', items: [{ key: 'M1', name: '전신 거울', only: ['슬라이딩장'] }] },
];
const SAVED = {
  'uid-1': {
    state: 'chosen',
    lines: [{ key: 'L1', name: '간접 조명', qty: '2.5', memo: ' 왼쪽 문 ' }, { key: 'L2', name: '센서등', qty: '1', memo: '' }],
    customs: [{ text: '모서리 둥글게' }],
  },
  'uid-2': { state: 'later', lines: [], customs: [] },
};
const NOTHING = { state: null, lines: [], customs: [] };
const OPTION = (name: string, key: string) => ({ kind: 'opt', key, name });

const cardHtml = (product: string, uid = ''): string => `
  <div class="pp-item" ${uid && `data-pp-uid="${uid}"`}>
    <input data-k="product_name" value="${product}">
    <div data-pp-optfield><div data-pp-opt-legacy>전에 적은 옵션: 조명</div></div>
  </div>`;

/** 고르기 창은 바깥 스크립트가 주는 것이라, 무엇을 보여 달라고 했는지만 적어 두는 가짜로 바꾼다. */
function openScreen(cards: string, catalog: string | null = JSON.stringify(CATALOG)): { card: HTMLElement; asked: Asked[] } {
  const listening = vi.spyOn(document, 'addEventListener');
  const root = document.body.appendChild(document.createElement('div'));
  root.innerHTML = '<div id="ppStatus"></div><div data-seed></div><div data-saved></div><div data-pp-items></div>';
  if (catalog !== null) need(root, '[data-seed]').setAttribute('data-pp-option-catalog', catalog);
  need(root, '[data-saved]').setAttribute('data-pp-item-options', JSON.stringify(SAVED));
  need(root, '[data-pp-items]').innerHTML = cards;
  const asked: Asked[] = [];
  vi.stubGlobal('ErpSpecPicker', { openMulti: (options: Asked) => { asked.push(options); } });
  bindOptions();
  onTestFinished(() => {
    for (const [type, listener, options] of listening.mock.calls) document.removeEventListener(type, listener, options);
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    root.remove();
  });
  return { card: need(root, '.pp-item'), asked };
}

function click(root: ParentNode, selector: string): void { need(root, selector).click(); }

function type(input: HTMLInputElement, text: string): void {
  input.value = text;
  input.dispatchEvent(new Event('input', { bubbles: true }));
}

/** 칸을 눌러 창을 열고, 고른 것을 확인까지 누른다. */
function choose(card: HTMLElement, asked: Asked[], payloads: (object | null)[] | null): void {
  click(card, '.pp-optempty, .pp-optmore');
  asked[asked.length - 1]!.onConfirm(payloads);
}

test('아직 고르지 않은 칸은 고르라는 단추 하나만 보인다', () => {
  const { card } = openScreen(cardHtml('붙박이장'));
  expect(textsOf(card, '.pp-optbox span')).toEqual(['옵션 고르기 — 없으면 "옵션 없음"', '▾']);
  expect(readOptions(card)).toEqual(NOTHING);
});

test('저장해 둔 옵션을 줄마다 이름 · 수 · 단위 · 위치로 그리고, 글로 적어 둔 옛 안내는 치운다', () => {
  const { card } = openScreen(cardHtml('붙박이장', 'uid-1'));
  expect(textsOf(card, '.pp-optline__name')).toEqual(['간접 조명', '센서등', '커스텀']);
  expect(textsOf(card, '.pp-optline__qty b')).toEqual(['2.5', '1']);
  expect(textsOf(card, '.pp-optline__unit')).toEqual(['m', '개']);
  expect(Array.from(card.querySelectorAll<HTMLInputElement>('.pp-optline__memo'), ({ value }) => value)).toEqual([' 왼쪽 문 ', '', '모서리 둥글게']);
  expect(card.querySelector('[data-pp-opt-legacy]')).toBeNull();
});

test('저장해 둔 옵션이 없는 품목은 글로 적어 둔 옛 안내를 남긴다', () => {
  const { card } = openScreen(cardHtml('붙박이장', 'uid-9'));
  expect(textOf(card, '[data-pp-opt-legacy]')).toBe('전에 적은 옵션: 조명');
});

test('"상담 후 정함"은 한 줄로 보이고, 지우면 다시 고를 수 있다', () => {
  const { card } = openScreen(cardHtml('붙박이장', 'uid-2'));
  expect(textOf(card, '.pp-optline--special .pp-optline__name')).toBe('상담 후 정함');
  click(card, '[aria-label="고른 것 지우기"]');
  expect(card.querySelector('.pp-optempty')).not.toBeNull();
  expect(readOptions(card)).toEqual(NOTHING);
});

test('수는 1 아래로도 999 위로도 가지 않는다', () => {
  const { card, asked } = openScreen(cardHtml('붙박이장'));
  choose(card, asked, [OPTION('센서등', 'L2')]);
  const qty = () => textOf(card, '.pp-optline__qty b');
  click(card, '[aria-label="센서등 수 줄이기"]');
  expect(qty()).toBe('1');
  click(card, '[aria-label="센서등 수 늘리기"]');
  expect(qty()).toBe('2');
  for (let i = 0; i < 1000; i += 1) click(card, '[aria-label="센서등 수 늘리기"]');
  expect(qty()).toBe('999');
});

test('적은 위치와 커스텀 글은 앞뒤 빈칸을 떼고 읽는다', () => {
  const { card } = openScreen(cardHtml('붙박이장', 'uid-1'));
  type(need(card, '[aria-label="센서등 위치"]'), ' 위 칸 ');
  type(need(card, '[aria-label="커스텀 내용"]'), ' 손잡이 없이 ');
  expect(readOptions(card)).toEqual({
    state: 'chosen',
    lines: [{ key: 'L1', name: '간접 조명', qty: '2.5', memo: '왼쪽 문' }, { key: 'L2', name: '센서등', qty: '1', memo: '위 칸' }],
    customs: [{ text: '손잡이 없이' }],
  });
});

test('줄을 모두 지우면 아직 고르지 않은 칸으로 돌아간다', () => {
  const { card } = openScreen(cardHtml('붙박이장', 'uid-1'));
  click(card, '[aria-label="간접 조명 지우기"]');
  expect(textsOf(card, '.pp-optline__name')).toEqual(['센서등', '커스텀']);
  click(card, '[aria-label="센서등 지우기"]');
  click(card, '[aria-label="커스텀 지우기"]');
  expect(card.querySelector('.pp-optempty')).not.toBeNull();
  expect(readOptions(card)).toEqual(NOTHING);
});

test('창에는 그 제품에서 고를 수 있는 옵션만 나온다', () => {
  const { card, asked } = openScreen(cardHtml('붙박이장'));
  click(card, '.pp-optempty');
  type(need(card, '[data-k="product_name"]'), ' 슬라이딩장 ');
  click(card, '.pp-optempty');
  const shown = asked.map(({ groups }) => groups.map(({ label, items }) => [label, ...items.map((item) => item.label)]));
  const always = [['없거나 아직 모를 때', '옵션 없음', '상담 후 정함'], ['조명', '간접 조명', '센서등']];
  const custom = ['목록에 없는 것', '커스텀(직접 적기)'];
  expect(shown).toEqual([[...always, custom], [...always, ['거울', '전신 거울'], custom]]);
  expect(asked[0]!.title).toBe('옵션 고르기');
  expect(asked[0]!.groups[1]!.items.map(({ meta }) => meta)).toEqual(['단위 m', '단위 개']);
});

test.each([
  ['uid-1', '.pp-optmore', ['o:간접 조명', 'o:센서등', 'c:custom']],
  ['', '.pp-optempty', []],
])('이미 고른 것은 창에 골라진 채로 열린다(%s)', (uid, opener, keys) => {
  const { card, asked } = openScreen(cardHtml('붙박이장', uid));
  click(card, opener);
  expect(asked[0]!.selectedKeys).toEqual(keys);
});

test('다시 고를 때 이미 있던 줄은 수와 위치를, 커스텀은 적은 글을 그대로 잇는다', () => {
  const { card, asked } = openScreen(cardHtml('슬라이딩장', 'uid-1'));
  choose(card, asked, [OPTION('전신 거울', 'M1'), null, OPTION('간접 조명', 'L1'), { kind: 'custom' }]);
  expect(readOptions(card)).toEqual({
    state: 'chosen',
    lines: [{ key: 'M1', name: '전신 거울', qty: '1', memo: '' }, { key: 'L1', name: '간접 조명', qty: '2.5', memo: '왼쪽 문' }],
    customs: [{ text: '모서리 둥글게' }],
  });
});

test.each<[string, (object | null)[] | null, object]>([
  ['옵션과 "옵션 없음"을 함께', [{ kind: 'none' }, OPTION('센서등', 'L2')], { state: 'chosen', lines: [{ key: 'L2', name: '센서등', qty: '1', memo: '' }], customs: [] }],
  ['커스텀만', [{ kind: 'custom' }], { state: 'chosen', lines: [], customs: [{ text: '' }] }],
  ['특별한 줄 둘을 함께', [{ kind: 'later' }, { kind: 'none' }], { state: 'later', lines: [], customs: [] }],
  ['아무것도 안', [], NOTHING],
  ['창이 빈 답을 주게', null, NOTHING],
])('%s 고르면 그에 맞게 남는다', (_, payloads, expected) => {
  const { card, asked } = openScreen(cardHtml('붙박이장'));
  choose(card, asked, payloads);
  expect(readOptions(card)).toEqual(expected);
});

test('고르기 창 스크립트가 없으면 눌러도 아무 일이 없다', () => {
  const { card } = openScreen(cardHtml('붙박이장'));
  vi.stubGlobal('ErpSpecPicker', undefined);
  click(card, '.pp-optempty');
  expect(readOptions(card)).toEqual(NOTHING);
});

test('항목을 더하면 새 칸만 그리고, 이미 그린 칸은 다시 그리지 않는다', () => {
  const { card } = openScreen(cardHtml('붙박이장', 'uid-1'));
  const drawn = need(card, '.pp-optbox');
  const items = need(document, '[data-pp-items]');
  items.insertAdjacentHTML('beforeend', cardHtml(''));
  items.dispatchEvent(new CustomEvent('pp:items-changed'));
  expect(need(card, '.pp-optbox')).toBe(drawn);
  expect(need(items, '.pp-item:last-child').querySelector('.pp-optempty')).not.toBeNull();
});

test.each([['실리지 않은', null], ['비어 있는(null)', 'null'], ['깨진', '[{']])('단가표가 %s 화면에서는 켜지지 않는다', (_, catalog) => {
  const { card } = openScreen(cardHtml('붙박이장', 'uid-1'), catalog);
  expect(card.querySelector('.pp-optbox')).toBeNull();
  expect(readOptions(card)).toBeNull();
});

test('옵션 칸이 없는 카드는 null 로 읽는다', () => {
  openScreen(cardHtml('붙박이장'));
  expect(readOptions(document.createElement('div'))).toBeNull();
});
