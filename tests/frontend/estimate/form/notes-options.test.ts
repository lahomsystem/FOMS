/** 비고와 추가 옵션 줄. 옛 화면과 새 화면에 같은 일을 하고 모양과 읽은 값을 견준다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { ChoiceCategory } from '../../../../frontend/estimate/state';
import { click, openNewPage, openOldPage, shape, type, type OldPage, type Page } from '../twin/page';

const calculateEstimate = vi.hoisted(() => vi.fn());
vi.mock('../../../../frontend/estimate/money/show-current', () => ({ calculateEstimate }));
vi.mock('../../../../frontend/estimate/picker/multi-add', () => ({ openNotePicker: () => false, openOptionPicker: () => false }));

const NOTES: ChoiceCategory[] = [
  { id: 1, name: '설치', options: [{ id: 1, name: '엘리베이터 없음' }, { id: 2, name: '오전 "먼저" & 전화' }, { id: 3, name: '' }] },
  { id: 2, name: '빈 묶음', options: [] },
  { id: 3, name: '제작', options: [{ id: 4, name: '손잡이 없음' }] },
];
const OPTIONS: ChoiceCategory[] = [
  { id: 1, name: '화장대', options: [{ id: 1, name: '화장대A', price: 150000 }, { id: 2, name: '거울', price: 0 }] },
  { id: 2, name: '서랍', options: [{ id: 3, name: '3단', price: 45000.5 }, { id: 4, name: '값 없음' }] },
  { id: 3, name: '빈 묶음', options: null },
];

interface Pair {
  old: OldPage;
  fresh: Page;
  notes: typeof import('../../../../frontend/estimate/form/notes');
  options: typeof import('../../../../frontend/estimate/form/option-rows');
  counted: { old: number };
  both(act: (page: Page) => void): void;
}

/** 옛것이 `style` 로 적던 '작업' 글 숨기기와 줄 바꿈 막기는 새 화면에서 클래스로 적는다. 줄 번호는 때마다 다르다. */
function look(page: Page, selector: string): string {
  return JSON.stringify(shape(page.document.querySelector(selector)))
    // 옛 화면이 칸 앞에 붙이는 고르기 창 단추는 고르기 창 시험이 본다.
    .replace(/\{"tag":"BUTTON","attributes":\["class=wd-cat-trigger.*?"▾"\]\}\]\},/g, '').replace(/ wd-cat-src/g, '').replace(/"data-wd-cat-enhanced=1",/g, '')
    .replace(/"style=visibility: ?hidden;?",?/g, '').replace(/"style=white-space: ?nowrap;?",?/g, '')
    .replace(/ invisible/g, '').replace(/ text-nowrap/g, '').replace(/"data-here=",?/g, '').replace(/data-option-id=[^"]+/g, 'data-option-id=').replace(/"style=",?/g, '').replace(/,\]/g, ']');
}

async function openPair(notesCategories = NOTES): Promise<Pair> {
  const notes = await import('../../../../frontend/estimate/form/notes');
  const options = await import('../../../../frontend/estimate/form/option-rows');
  const setup = { still: true, categories: OPTIONS, notesCategories };
  const old = await openOldPage(setup);
  const fresh = openNewPage(setup);
  const counted = { old: 0 };
  const { WdCalculatorAdditionalOptionsUI: ui, WdCalculatorNotesUI, WdCalculatorAddOptionButton, WdCalculatorMultiAddPicker: picker } = old.names;
  if (picker) Object.assign(picker, { openNotes: () => false, openOptions: () => false });
  ui.configure({ getCategories: () => OPTIONS, getCalculateEstimate: () => () => { counted.old += 1; } });
  WdCalculatorNotesUI.initNotesUi();
  WdCalculatorAddOptionButton.configure({ appendAdditionalOptionRow: ui.appendAdditionalOptionRow });
  WdCalculatorAddOptionButton.initAddOptionButton();
  notes.startNotes();
  options.startAddOptionButton();
  (await import('../../../../frontend/estimate/money/amount-input')).startAmountInputs();
  const pair: Pair = { old, fresh, notes, options, counted, both: (act) => { act(old); act(fresh); same(pair); } };
  same(pair);
  return pair;
}

function same({ old, fresh, notes, options, counted }: Pair): void {
  for (const list of ['#notesContainer', '#additionalOptionsContainer']) expect(look(fresh, list)).toBe(look(old, list));
  expect(notes.collectNotes()).toBe(old.names.WdCalculatorNotesUI.collectNotes());
  expect(options.readOptionRows()).toEqual(JSON.parse(JSON.stringify(old.names.WdCalculatorAdditionalOptionsUI.readAdditionalOptionRowsFromUI())));
  expect(calculateEstimate).toHaveBeenCalledTimes(counted.old);
}

function nth(page: Page, selector: string, index: number): HTMLInputElement {
  return page.document.querySelectorAll<HTMLInputElement>(selector)[index]!;
}

/** 여러 줄 가운데 하나만 가리키게 표시를 달아 준다. */
function at(page: Page, selector: string, index: number): string {
  page.document.querySelectorAll('[data-here]').forEach((element) => element.removeAttribute('data-here'));
  nth(page, selector, index).setAttribute('data-here', '');
  return '[data-here]';
}

function pick(page: Page, selector: string, index: number, value: string): void {
  const select = nth(page, selector, index);
  select.value = value;
  select.dispatchEvent(new (page.window as any).Event('change', { bubbles: true }));
}

beforeEach(() => {
  vi.resetModules();
  calculateEstimate.mockReset();
});
afterEach(() => vi.unstubAllGlobals());

describe('비고', () => {
  it('더하고 · 고르고 · 직접 적고 · 지운다', async () => {
    const pair = await openPair();
    const { both } = pair;
    both((page) => click(page, at(page, '#btnAddNote', 0)));
    both((page) => click(page, at(page, '#btnAddNote', 0)));
    both((page) => pick(page, '.note-select', 0, '설치 > 오전 "먼저" & 전화'));
    both((page) => click(page, at(page, '.toggle-note-type', 1)));
    both((page) => type(page, at(page, '.note-input', 2), '계단 1234567개 2400 999 <b>'));
    both((page) => nth(page, '.note-input', 2).dispatchEvent(new (page.window as any).Event('blur')));
    both((page) => click(page, at(page, '.toggle-note-type', 0)));
    both((page) => click(page, at(page, '.toggle-note-type', 2)));
    both((page) => click(page, at(page, '.toggle-note-type', 2)));
    both((page) => click(page, at(page, '.remove-note', 1)));
    both((page) => click(page, at(page, '.remove-note', 0)));
    both((page) => click(page, at(page, '.remove-note', 0)));
  });

  it.each([null, '', '  \n ', '제작 > 손잡이 없음', ' 설치 > 엘리베이터 없음 \n\n직접 적은 "글" 12345\n설치 > 없는 것'])('저장된 글 %j 을 줄로 되살린다', async (text) => {
    const pair = await openPair();
    pair.old.names.WdCalculatorNotesUI.loadNotes(text);
    pair.notes.loadNotes(text);
    same(pair);
    expect(pair.notes.formatNotesText(text)).toBe(pair.old.names.WdCalculatorNotesUI.formatNotesText(text));
    pair.old.names.WdCalculatorNotesUI.resetNotesToEmpty();
    pair.notes.resetNotes();
    same(pair);
  });

  it('저장해 둔 비고가 없으면 앞에 적힌 줄이 그대로 남는다', async () => {
    const pair = await openPair([]);
    pair.both((page) => click(page, at(page, '.toggle-note-type', 0)));
    pair.both((page) => type(page, at(page, '.note-input', 0), '앞 견적의 글'));
    pair.old.names.WdCalculatorNotesUI.loadNotes('새 견적의 글');
    pair.notes.loadNotes('새 견적의 글');
    same(pair);
  });

  it('여럿을 한 번에 붙인다. 빈 줄 하나뿐이면 그 자리에 넣는다', async () => {
    const pair = await openPair();
    for (const values of [[], ['  '], ['설치 > 엘리베이터 없음', '없는 비고'], ['제작 > 손잡이 없음']]) {
      pair.old.names.WdCalculatorNotesUI.addNotesBulk(values);
      pair.notes.addNotesBulk(values);
      same(pair);
    }
  });
});

describe('추가 옵션', () => {
  it('더하고 · 고르고 · 직접 적고 · 지운다', async () => {
    const { both } = await openPair();
    both((page) => click(page, at(page, '#addOptionBtn', 0)));
    both((page) => type(page, at(page, '[data-option-quantity]', 0), '0'));
    both((page) => pick(page, '[data-category-option-select]', 0, '화장대|화장대A|150000'));
    both((page) => type(page, at(page, '[data-option-quantity]', 0), '3'));
    both((page) => pick(page, '[data-category-option-select]', 0, '서랍|3단|45000.5'));
    both((page) => click(page, at(page, '#addOptionBtn', 0)));
    both((page) => pick(page, '[data-category-option-select]', 1, '화장대|거울|0'));
    both((page) => pick(page, '[data-category-option-select]', 0, ''));
    both((page) => click(page, at(page, '[data-toggle-direct-input]', 1)));
    both((page) => type(page, at(page, '[data-option-name]', 1), '직접 "적은" 것'));
    both((page) => type(page, at(page, '[data-option-price]', 1), '-12,000'));
    both((page) => type(page, at(page, '[data-option-quantity]', 1), ''));
    both((page) => click(page, at(page, '[data-toggle-direct-input]', 1)));
    both((page) => click(page, at(page, '.remove-option-btn', 0)));
  });

  it('저장된 옵션을 되살린다', async () => {
    const pair = await openPair();
    const { both } = pair;
    const saved = [
      { name: '화장대A', price: 99000, quantity: 2 }, { name: '화장대 > 화장대A', price: '150000.7', quantity: '3' }, null,
      { name: '', price: 5 }, { name: '깎기', price: -5000, quantity: 0 }, { name: '값 "없음"' }, { name: '거울', price: 'x', quantity: null },
    ] as any[];
    const box = (page: Page) => page.document.querySelector('#additionalOptionsContainer');
    pair.old.names.WdCalculatorAdditionalOptionsUI.loadAdditionalOptionRows(box(pair.old), saved, { formatPriceOnInput: true });
    pair.options.loadOptionRows(box(pair.fresh), saved, { formatPriceOnInput: true });
    same(pair);
    both((page) => type(page, at(page, '[data-option-price]', 1), '1234567'));
    for (const value of [null, undefined, []]) {
      pair.old.names.WdCalculatorAdditionalOptionsUI.loadAdditionalOptionRows(box(pair.old), value);
      pair.options.loadOptionRows(box(pair.fresh), value);
    }
    same(pair);
  });
});
