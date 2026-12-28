/** 여러 개 고르기 창. 추가 옵션과 비고를 옛 화면과 새 화면에서 똑같이 고른다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { type, type Page } from '../twin/page';
import { all, dropBody, escape, ODD, openPair, press, turn, type Pair } from './pair';

const list = vi.hoisted(() => ({ refreshEstimateCard: vi.fn(), renderEstimatesList: vi.fn(), updateExistingEstimate: vi.fn() }));
vi.mock('../../../../frontend/estimate/list/render', () => list);
vi.mock('../../../../frontend/estimate/list/add', () => list);

beforeEach(() => {
  vi.resetModules();
  list.refreshEstimateCard.mockReset();
  list.updateExistingEstimate.mockReset();
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
});
afterEach(async () => {
  (await import('../../../../frontend/estimate/state')).setEditingEstimateId(null);
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  dropBody();
});

const search = (value: string) => (page: Page) => type(page, '.wd-madd-search-input', value, ['input']);
const CHECK = '.wd-madd-opt__cb';
const ADD = '.wd-madd-btn--primary';

describe.each([['추가 옵션', '#addOptionBtn'], ['비고', '#btnAddNote']])('%s 여러 개 고르기', (_name, opener) => {
  it('펼치고 찾고 여러 개 골라 넣는다', async () => {
    const pair = await openPair();
    await pair.both(press(opener));
    expect(all(pair.fresh, '.wd-madd-panel.is-open')).toHaveLength(1);
    expect(all<HTMLButtonElement>(pair.fresh, ADD)[0]!.disabled).toBe(true);
    await pair.both(press(ADD));
    await pair.both(press('.wd-madd-group__head'));
    await pair.both(press('.wd-madd-group__head'));
    for (const query of ['  <a> ', '없는 말', '원', '']) await pair.both(search(query));
    for (const index of [1, 0, 2, 0]) await pair.both(press(CHECK, index));
    await pair.both(press(opener));
    await pair.both(press(ADD));
    expect(all(pair.fresh, '.wd-madd-panel.is-open')).toHaveLength(0);
    await pair.both((page) => type(page, '.base-width-input', '2400'));
    await pair.both(press(opener));
    expect(all<HTMLInputElement>(pair.fresh, CHECK).filter((box) => box.checked)).toHaveLength(0);
  });

  it('✕, 바깥, Escape 로 그만두면 아무 줄도 안 생긴다', async () => {
    const pair = await openPair();
    for (const close of [press('.wd-madd-panel__close'), press('.wd-madd-backdrop'), escape]) {
      await pair.both(press(opener));
      await pair.both(press(CHECK));
      await pair.both(search('거'));
      await pair.both(close);
      expect(all(pair.fresh, '.wd-madd-panel.is-open')).toHaveLength(0);
    }
    await pair.both(escape);
  });

  it('직접입력 행과, 단가표가 빈 회사', async () => {
    const pair = await openPair({ categories: [], notesCategories: [] });
    await pair.both(press(opener));
    expect(all(pair.fresh, '.wd-madd-empty')).toHaveLength(1);
    await pair.both(press('.wd-madd-btn--ghost'));
    await pair.both(press(opener));
  });

  it('좁은 화면에서는 아래에서 올라온다', async () => {
    const pair = await openPair({}, (page) => {
      vi.spyOn(page.window, 'matchMedia').mockImplementation(() => ({ matches: true }) as MediaQueryList);
    });
    await pair.both(press(opener));
    expect(all(pair.fresh, '.wd-madd-panel--sheet')).toHaveLength(1);
  });
});

/** 견적 'e1' 을 고치고 있는 것처럼 만든다. */
async function editing(pair: Pair) {
  const card = () => [{ id: 'e0', displayName: '앞 견적' }, { id: 'e1', displayName: '고치는 견적' }];
  const calls = { old: [] as unknown[], fresh: [] as unknown[] };
  const { names } = pair.old;
  names.WdCalculatorEstimatesState.setEstimates(card());
  names.WdCalculatorEditingEstimateId.setEditingEstimateId('e1');
  names.WdCalculatorAddEstimate.updateExistingEstimate = (_estimates: unknown, index: number, next: unknown) =>
    calls.old.push(JSON.parse(JSON.stringify(['갱신', index, next])));
  names.WdCalculatorRenderEstimatesList.refreshEstimateCard = (id: string) => calls.old.push(['카드', id]);
  const state = await import('../../../../frontend/estimate/state');
  state.setEstimates(card());
  state.setEditingEstimateId('e1');
  list.updateExistingEstimate.mockImplementation((_estimates, index, next) =>
    calls.fresh.push(JSON.parse(JSON.stringify(['갱신', index, next]))));
  list.refreshEstimateCard.mockImplementation((id) => calls.fresh.push(['카드', id]));
  return async (ms: number) => {
    await turn(ms);
    expect(calls.fresh).toEqual(calls.old);
    return calls.fresh.length;
  };
}

describe('고치는 중인 견적 카드', () => {
  async function withProduct(): Promise<Pair> {
    const pair = await openPair();
    await pair.both(press('.base-component-row .wd-cat-trigger'));
    await pair.both(press('.wd-cat-group__list .wd-cat-opt'));
    await pair.both((page) => type(page, '.base-width-input', '2400'));
    return pair;
  }

  it('고른 것을 넣으면 곧바로, 적거나 지우면 150밀리초 뒤에 따라간다', async () => {
    const pair = await withProduct();
    const after = await editing(pair);
    await pair.both(press('#addOptionBtn'));
    await pair.both(press(CHECK));
    await pair.both(press(ADD));
    const added = await after(0);
    expect(added).toBeGreaterThanOrEqual(2);
    const settled = await after(200);
    await pair.both((page) => type(page, '.option-quantity-input', '3'));
    expect(await after(149)).toBe(settled);
    expect(await after(1)).toBe(settled + 2);
    await pair.both(press('.remove-option-btn'));
    expect(await after(150)).toBe(settled + 4);
  });

  it('비고를 넣어도 따라간다', async () => {
    const pair = await withProduct();
    const after = await editing(pair);
    await pair.both(press('#btnAddNote'));
    await pair.both(press(CHECK, 1));
    await pair.both(press(ADD));
    expect(await after(200)).toBeGreaterThanOrEqual(2);
    expect(all(pair.fresh, '#notesDisplay')[0]!.textContent).toContain(ODD);
  });

  it('고치는 중이 아니면 손대지 않는다', async () => {
    const pair = await withProduct();
    await pair.both(press('#addOptionBtn'));
    await pair.both(press(CHECK));
    await pair.both(press(ADD));
    await turn(200);
    expect(list.updateExistingEstimate).not.toHaveBeenCalled();
    expect(list.refreshEstimateCard).not.toHaveBeenCalled();
  });
});

describe('이름에 따옴표와 꺾쇠', () => {
  const odd = [{ id: 1, name: ODD, options: [{ id: 1, name: ODD, price: 1000 }] }];

  it('창에는 옛것처럼 글자로만 보이고, 넣은 옵션 줄은 이름을 그대로 지닌다', async () => {
    const pair = await openPair({ categories: odd, notesCategories: odd });
    await pair.both(press('#addOptionBtn'));
    await pair.both(press('.wd-madd-group__head'));
    await pair.both(search('<a>'));
    await pair.both(press(CHECK));
    // 옛 옵션 줄은 이름을 이스케이프하지 않고 넣어 깨지므로, 넣은 뒤는 새 화면만 본다.
    press(ADD)(pair.fresh);
    await turn();
    expect(all<HTMLSelectElement>(pair.fresh, '.category-option-select')[0]!.value).toBe(`${ODD}|${ODD}|1000`);
    expect(all<HTMLInputElement>(pair.fresh, '[data-option-price]')).toHaveLength(1);
    expect(all(pair.fresh, '.additional-option-item .wd-cat-trigger')[0]!.textContent).toContain(`${ODD} > ${ODD}`);
  });

  it('비고는 넣은 뒤까지 같다', async () => {
    const pair = await openPair({ notesCategories: odd });
    await pair.both(press('#btnAddNote'));
    await pair.both(press(CHECK));
    await pair.both(press(ADD));
    expect(all(pair.fresh, '#notesDisplay')[0]!.textContent).toBe(`${ODD} > ${ODD}`);
  });
});
