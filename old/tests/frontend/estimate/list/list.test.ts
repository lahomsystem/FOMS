/** 견적을 더하고 · 고치고 · 베끼고 · 지우고 · 이름을 바꾸는 일을 옛 화면과 새 화면에 똑같이 시켜 견준다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { type, type Page } from '../twin/page';
import { dropListeners, names, openPair, press, type Pair } from './pair';

vi.mock('../../../../frontend/estimate/picker/multi-add', () => ({ openNotePicker: () => false, openOptionPicker: () => false }));

const ADD = '#addEstimateBtn';
const EDIT = '.edit-estimate-btn';
const RENAME = '.edit-estimate-name-btn';
const COPY = '.copy-estimate-btn';
const DELETE = '.delete-estimate-btn[title="삭제"]';
const CARD = '.card[data-estimate-id]';
const NAME = '.estimate-display-name-input';

let errors: ReturnType<typeof vi.spyOn>;
beforeEach(() => {
  vi.spyOn(console, 'log').mockImplementation(() => undefined);
  errors = vi.spyOn(console, 'error').mockImplementation(() => undefined);
});
afterEach(() => {
  dropListeners();
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

function write(page: Page, productId: string, width: string): void {
  type(page, '.base-product-select', productId);
  type(page, '.base-width-input', width);
}

/** 옵션과 비고까지 있는 견적 하나와 간단한 견적 하나를 담는다. */
async function addTwo({ both }: Pair): Promise<void> {
  await both((page) => type(page, '#customerName', ' 김철수 '));
  await both((page) => write(page, '1', '1200+1200'));
  await both((page) => press(page, '#addOptionBtn'));
  await both((page) => type(page, '[data-category-option-select]', '서랍|3단|45000'));
  await both((page) => type(page, '[data-option-quantity]', '2'));
  await both((page) => type(page, '.note-select', '설치 > 사다리차'));
  await both((page) => press(page, ADD));
  await both((page) => write(page, '2', '3000'));
  await both((page) => press(page, ADD));
}

/** 가로까지 적은 구성품 줄을 하나 더 만든다. */
function addComponent(page: Page): void {
  press(page, '#addBaseComponentBtn');
  type(page, '.base-component-row:last-child .base-product-select', '1');
  type(page, '.base-component-row:last-child .base-width-input', '600');
}

function key(page: Page, selector: string, init: KeyboardEventInit): void {
  const event = new (page.window as any).KeyboardEvent('keydown', { bubbles: true, cancelable: true, ...init });
  page.document.querySelector(selector)!.dispatchEvent(event);
}

describe('견적 추가', () => {
  it('하나 · 둘 · 셋 · 넷을 담는 동안 목록과 전체 합계가 같다', async () => {
    const pair = await openPair();
    await addTwo(pair);
    for (const width of ['900', '2410']) {
      await pair.both((page) => write(page, '1', width));
      await pair.both((page) => press(page, ADD));
    }
    expect(pair.state.getEstimates()).toHaveLength(4);
    expect(pair.fresh.document.querySelectorAll(CARD)).toHaveLength(4);
    expect(pair.fresh.document.querySelector('#customerName')).toMatchObject({ value: '김철수' });
  });

  it('적은 것이 없으면 알리고, 담아 둔 견적이 있으면 저장 단추를 보인다', async () => {
    const { both, fresh, open } = await openPair();
    await both((page) => press(page, ADD));
    await both((page) => type(page, '.base-width-input', '가로 모름'));
    await both((page) => press(page, ADD));
    expect(fresh.said).toContain('알림: 견적 정보를 입력해주세요.');
    await open([{ id: 5, productName: '담긴 견적', widthMm: 900, basePrice: 1 }]);
    await both((page) => { page.document.querySelector<HTMLElement>('#saveEstimateBtn')!.style.display = 'none'; });
    await both((page) => press(page, ADD));
    expect(fresh.document.querySelector<HTMLElement>('#saveEstimateBtn')!.style.display).toBe('block');
  });

  it('제품 목록을 아직 못 받았으면 기다리라고 알린다', async () => {
    const { both, fresh, open } = await openPair({ products: [] });
    await open([{ id: 5, productId: 1, widthMm: 900, basePrice: 1 }]);
    await both((page) => press(page, EDIT));
    await both((page) => press(page, ADD));
    expect(fresh.said).toEqual(['알림: 제품 목록을 아직 불러오지 못했습니다. 잠시 뒤에 다시 누르거나 화면을 새로 고쳐 주세요.']);
  });

  it('고객명이 빈칸뿐이면 적은 그대로 둔다', async () => {
    const { both, fresh } = await openPair();
    await both((page) => type(page, '#customerName', '  '));
    await both((page) => write(page, '1', '900'));
    await both((page) => press(page, ADD));
    expect(fresh.document.querySelector('#customerName')).toMatchObject({ value: '  ' });
  });
});

describe('견적 고치기', () => {
  it('제품이나 가로가 그대로면 고쳐 둔 이름을 지키고, 바뀌면 새로 짓는다', async () => {
    const pair = await openPair();
    const { both, state } = pair;
    await addTwo(pair);
    const [firstId] = state.getEstimates().map(({ id }) => id);
    await both((page) => press(page, RENAME));
    await both((page) => { page.document.querySelector<HTMLTextAreaElement>(NAME)!.value = '안방 장'; press(page, '.estimate-display-name-save-btn'); });
    await both((page) => press(page, EDIT));
    await both((page) => type(page, '[data-option-quantity]', '5'));
    await both((page) => press(page, ADD));
    expect(names(state.getEstimates())[0]).toBe('안방 장');
    for (const change of [(page: Page) => type(page, '.base-width-input', '2500'), (page: Page) => type(page, '.base-width-input', '2000+500'),
      (page: Page) => type(page, '.base-product-select', '2'), addComponent]) {
      state.getEstimates()[0]!.displayName = '안방 장';
      pair.old.names.WdCalculatorEstimatesState.getEstimates()[0].displayName = '안방 장';
      await both((page) => press(page, EDIT));
      await both(change);
      await both((page) => press(page, ADD));
      expect(names(state.getEstimates())[0]).not.toBe('안방 장');
    }
    expect(state.getEstimates().map(({ id }) => id)[0]).toBe(firstId);
    expect(state.getEstimates()).toHaveLength(2);
  });

  it('카드 바탕을 눌러도 열리고, 고치는 중에 다른 견적을 누르면 묻는다', async () => {
    const pair = await openPair();
    await addTwo(pair);
    await pair.both((page) => press(page, `${CARD} .card-body`, 1));
    await pair.both((page) => press(page, EDIT, 0));
    expect(pair.fresh.said).toHaveLength(1);
    await pair.both((page) => press(page, `${EDIT} i`, 1));
    await pair.both((page) => press(page, '#totalEstimatesSummary .card-body'));
  });

  it('묻는 창에서 그만두면 고치던 견적이 그대로다', async () => {
    const pair = await openPair({ confirm: false });
    await addTwo(pair);
    await pair.both((page) => press(page, EDIT));
    await pair.both((page) => type(page, '.base-width-input', '777'));
    await pair.both((page) => press(page, EDIT, 1));
    await pair.both((page) => press(page, DELETE));
    expect(pair.state.getEstimates()).toHaveLength(2);
    expect(pair.fresh.said).toHaveLength(2);
  });

  it('고치던 견적이 목록에서 사라졌으면 알린다', async () => {
    const pair = await openPair();
    await addTwo(pair);
    await pair.both((page) => press(page, EDIT));
    pair.state.setEditingEstimateId('없는 번호');
    pair.old.names.WdCalculatorEditingEstimateId.setEditingEstimateId('없는 번호');
    await pair.both((page) => press(page, ADD));
    expect(pair.fresh.said).toEqual(['알림: 수정할 견적을 찾을 수 없습니다.']);
  });

  it('없는 번호나 빈 번호를 열면 알린다', async () => {
    const pair = await openPair();
    const { loadEstimateToInputForm } = await import('../../../../frontend/estimate/list/load-to-form');
    const logged = vi.spyOn(console, 'error').mockReturnValue();
    for (const id of ['없음', '', null]) {
      pair.old.names.WdCalculatorLoadEstimateToInputForm.loadEstimateToInputForm(id);
      loadEstimateToInputForm(id);
      pair.same();
    }
    expect(pair.fresh.said).toEqual(['알림: 견적을 찾을 수 없습니다. (ID: 없음)', '알림: 잘못된 견적 ID입니다.', '알림: 잘못된 견적 ID입니다.']);
    const lines = [['견적을 찾을 수 없습니다.'], ['Requested ID:', '없음'], ['Available IDs:', []]];
    expect(logged.mock.calls).toEqual([...lines, ...lines, ...Array.from({ length: 4 }, () => ['Invalid estimate ID'])]);
  });

  it('입력 칸으로 화면을 옮긴다. 휴대폰 화면에서는 옮기지 않는다', async () => {
    const pair = await openPair();
    await addTwo(pair);
    const moved: unknown[] = [];
    for (const page of [pair.old, pair.fresh]) {
      page.document.querySelector('#baseComponentsContainer')!.scrollIntoView = (how) => void moved.push(how);
    }
    await pair.both((page) => press(page, EDIT));
    expect(moved).toHaveLength(2);
    expect(moved[1]).toEqual(JSON.parse(JSON.stringify(moved[0])));
    await pair.both((page) => { page.document.body.classList.add('wd-builder'); press(page, EDIT, 1); });
    document.body.classList.remove('wd-builder');
    expect(moved).toHaveLength(2);
  });

  it('옮겨 적다 넘어지면 까닭을 알리고 다시 누를 수 있다', async () => {
    const pair = await openPair();
    await pair.open([{ id: 5, productId: 1, widthMm: 900 }]);
    for (const page of [pair.old, pair.fresh]) page.document.querySelector('#additionalOptionsContainer')!.remove();
    for (const page of [pair.old, pair.fresh]) press(page, EDIT);
    for (const page of [pair.old, pair.fresh]) expect(page.said[0]).toMatch(/^알림: 견적을 불러오는 중 오류가 발생했습니다: ./);
    expect(pair.state.isLoadingEstimate()).toBe(false);
    expect(errors).toHaveBeenCalled();
  });
});

describe('복사와 삭제', () => {
  it('바로 뒤에 베끼고, 베낀 것을 고쳐도 원래 견적은 그대로다', async () => {
    const pair = await openPair();
    await addTwo(pair);
    await pair.both((page) => press(page, COPY));
    const [first, copied] = pair.state.getEstimates();
    expect(copied!.displayName).toBe(`${first!.displayName} (복사)`);
    expect(copied!.id).not.toBe(first!.id);
    expect(copied!.options).not.toBe(first!.options);
    await pair.both((page) => press(page, EDIT, 1));
    await pair.both((page) => type(page, '[data-option-quantity]', '9'));
    await pair.both((page) => press(page, ADD));
    expect(pair.state.getEstimates().map(({ options }) => options?.[0]?.quantity)).toEqual([2, 9, undefined]);
  });

  it('지우면 그 견적만 빠지고, 마지막 하나까지 지운다', async () => {
    const pair = await openPair();
    await addTwo(pair);
    const [, second] = names(pair.state.getEstimates());
    await pair.both((page) => press(page, DELETE));
    expect(names(pair.state.getEstimates())).toEqual([second]);
    await pair.both((page) => press(page, DELETE));
    expect(pair.state.getEstimates()).toEqual([]);
    expect(pair.fresh.said).toHaveLength(2);
  });

  it('고치던 견적을 지우면 새로 추가하는 단추로 돌아온다', async () => {
    const pair = await openPair();
    await addTwo(pair);
    await pair.both((page) => press(page, EDIT));
    await pair.both((page) => press(page, DELETE, 1));
    expect(pair.state.getEditingEstimateId()).not.toBeNull();
    await pair.both((page) => press(page, DELETE));
    expect(pair.state.getEditingEstimateId()).toBeNull();
    await pair.both((page) => press(page, ADD));
  });
});

describe('이름 고치기', () => {
  const rename = (page: Page, written: string) => { page.document.querySelector<HTMLTextAreaElement>(NAME)!.value = written; };

  it('저장 단추와 Enter 로 바꾸고, 비워 두면 앞 이름이 남는다', async () => {
    const pair = await openPair();
    await addTwo(pair);
    await pair.both((page) => press(page, RENAME, 1));
    await pair.both((page) => press(page, RENAME, 0)); // 이미 열린 창이 그대로다.
    await pair.both((page) => { rename(page, '  거실 "장" <둘>\n둘째 줄 '); press(page, '.estimate-display-name-save-btn'); });
    await pair.both((page) => press(page, RENAME, 0));
    await pair.both((page) => { rename(page, '안방'); key(page, NAME, { key: 'Enter' }); });
    await pair.both((page) => press(page, RENAME, 0));
    await pair.both((page) => { rename(page, '  '); key(page, NAME, { key: 'Enter' }); });
    expect(names(pair.state.getEstimates())).toEqual(['안방', '거실 "장" <둘>\n둘째 줄']);
  });

  it('취소 · 바깥 · Escape 는 닫기만 하고, 글자 조합과 줄 바꿈은 닫지 않는다', async () => {
    const pair = await openPair();
    await addTwo(pair);
    const before = names(pair.state.getEstimates());
    const window = () => pair.fresh.document.querySelector('.wd-name-modal');
    for (const close of [(page: Page) => press(page, '.estimate-display-name-cancel-btn'), (page: Page) => press(page, '.wd-name-modal'), (page: Page) => key(page, NAME, { key: 'Escape' })]) {
      await pair.both((page) => press(page, RENAME));
      await pair.both((page) => rename(page, '버릴 이름'));
      for (const init of [{ key: 'Enter', shiftKey: true }, { key: 'Enter', isComposing: true }, { key: 'a' }]) await pair.both((page) => key(page, NAME, init));
      await pair.both((page) => press(page, '.wd-name-modal__box'));
      expect(window()).not.toBeNull();
      await pair.both(close);
      expect(window()).toBeNull();
    }
    expect(names(pair.state.getEstimates())).toEqual(before);
  });
});
