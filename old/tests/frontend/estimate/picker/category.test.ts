/** 분류별 고르기 창. 제품 · 옵션 · 비고 칸에 붙은 단추를 옛 화면과 새 화면에서 똑같이 누른다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { type } from '../twin/page';
import { all, dropBody, escape, NOTES, openPair, press, turn, type Pair } from './pair';

const list = vi.hoisted(() => ({ refreshEstimateCard: vi.fn(), renderEstimatesList: vi.fn(), updateExistingEstimate: vi.fn() }));
vi.mock('../../../../frontend/estimate/list/render', () => list);
vi.mock('../../../../frontend/estimate/list/add', () => list);

beforeEach(() => {
  vi.resetModules();
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  dropBody();
});

const PRODUCT = '.base-component-row .wd-cat-trigger';
const NOTE = '.note-item .wd-cat-trigger';
const OPTION = '.additional-option-item .wd-cat-trigger';

/** 옵션 줄 하나를 직접 입력으로 넣고 고르기 칸으로 바꾼다. */
async function addOptionRow(pair: Pair): Promise<void> {
  await pair.both(press('#addOptionBtn'));
  await pair.both(press('.wd-madd-btn--ghost'));
  await pair.both(press('[data-toggle-direct-input]'));
}

describe('고르기 단추', () => {
  it('세 칸에 붙고, 새로 생긴 줄에도 붙는다', async () => {
    const pair = await openPair();
    expect(all(pair.fresh, '.wd-cat-trigger')).toHaveLength(2);
    await addOptionRow(pair);
    expect(all(pair.fresh, '.wd-cat-trigger')).toHaveLength(3);
    await pair.both(press('[data-toggle-direct-input]'));
    expect(all(pair.fresh, OPTION)[0]!.style.display).toBe('none');
    await pair.both(press('[data-toggle-direct-input]'));
    expect(all(pair.fresh, OPTION)[0]!.style.display).toBe('');
  });
});

describe('고르기 창', () => {
  it('제품을 묶음을 펼쳐 고르면 칸 값과 단추 글과 셈이 따라온다', async () => {
    const pair = await openPair();
    await pair.both(press(PRODUCT));
    expect(all(pair.fresh, '.wd-cat-panel.is-open')).toHaveLength(1);
    await pair.both(press('.wd-cat-group__head'));
    await pair.both(press('.wd-cat-group__head'));
    await pair.both(press('.wd-cat-group__head'));
    await pair.both(press('.wd-cat-group__list .wd-cat-opt'));
    expect(all<HTMLSelectElement>(pair.fresh, '.base-product-select')[0]!.value).not.toBe('');
    await pair.both((page) => type(page, '.base-width-input', '2400'));
    await pair.both(press(PRODUCT));
    expect(all(pair.fresh, '.wd-cat-opt.is-selected')).toHaveLength(1);
    await pair.both(press('.wd-cat-opt--placeholder'));
  });

  it('비고와 옵션을 고른다. 따옴표와 꺾쇠가 든 비고도 글자로만 보인다', async () => {
    const pair = await openPair();
    await pair.both(press(NOTE));
    await pair.both(press('.wd-cat-group__head'));
    await pair.both(press('.wd-cat-group__list .wd-cat-opt', 1));
    expect(all(pair.fresh, NOTE)[0]!.textContent).toContain('<A>');
    await addOptionRow(pair);
    await pair.both(press(OPTION));
    await pair.both(press('.wd-cat-group__list .wd-cat-opt', 0));
    await pair.both((page) => type(page, '.base-width-input', '2400'));
  });

  it('✕, 바깥, Escape 로 닫고 값은 그대로다', async () => {
    const pair = await openPair();
    for (const close of [press('.wd-cat-panel__close'), press('.wd-cat-backdrop'), escape]) {
      await pair.both(press(NOTE));
      await pair.both(close);
      expect(all(pair.fresh, '.wd-cat-panel.is-open')).toHaveLength(0);
    }
    await pair.both(escape);
  });

  it('단가표가 빈 회사는 처음 줄만 보인다', async () => {
    const pair = await openPair({ products: [], categories: [], notesCategories: [] });
    await pair.both(press(NOTE));
    await pair.both(press(PRODUCT));
  });

  it('좁은 화면에서는 아래에서 올라오고, 화면 크기가 바뀌면 모양을 바꾼다', async () => {
    let narrow = true;
    const pair = await openPair({ notesCategories: NOTES }, (page) => {
      vi.spyOn(page.window, 'matchMedia').mockImplementation(() => ({ matches: narrow }) as MediaQueryList);
    });
    await pair.both(press(NOTE));
    expect(all(pair.fresh, '.wd-cat-panel--sheet')).toHaveLength(1);
    narrow = false;
    await pair.both((page) => page.window.dispatchEvent(new (page.window as any).Event('resize')));
    await turn(50);
    expect(all(pair.fresh, '.wd-cat-panel--dropdown')).toHaveLength(1);
  });

  it.each([
    ['아래', 100], ['아래가 좁아 위', 700], ['맨 위', 2], ['맨 아래', 760], ['가운데', 400],
  ])('단추가 %s 쪽에 있을 때 같은 자리에 뜨고, 굴리면 따라간다', async (_name, top) => {
    let at = top;
    const pair = await openPair({}, (page) => {
      vi.spyOn((page.window as any).HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(() =>
        ({ top: at, bottom: at + 30, left: 900, right: 1000, width: 100, height: 30 }) as DOMRect);
      (page.window as any).fomsUiZoom = () => 1.25;
    });
    await pair.both(press(NOTE));
    at = 300;
    await pair.both((page) => page.window.dispatchEvent(new (page.window as any).Event('scroll')));
    await pair.both(press('.wd-cat-panel__close'));
    at = 500;
    await pair.both((page) => page.window.dispatchEvent(new (page.window as any).Event('scroll')));
  });
});
