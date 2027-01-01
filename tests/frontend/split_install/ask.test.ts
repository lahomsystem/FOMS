/** 주문 화면의 분할시공: 도면을 고르는 창, 경고 줄과 차수 줄, 시공일 아래의 작은 글, 저장한 뒤 묻는 일. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { askAfterSave } from '../../../frontend/split_install/ask/after-save';
import { onPress, startSlot } from '../../../frontend/split_install/ask/slot';
import type { OrderSplit } from '../../../frontend/split_install/ask/types';
import { need, press, settled, textOf, textsOf } from '../support/screen';

const OPEN: OrderSplit = {
  order_id: 7, mutation_version: 3, can_pick: true,
  rows: [
    { title: '1차 12/28', names: '홈바장', word: '시공 전', tone: '' },
    { title: '2차 1/6', names: '냉장고장', word: '시공 전', tone: 'is-now' },
  ],
  rounds: [
    { no: 1, day: '2026-12-28', label: '12/28', products: [{ ref: 'bar', name: '홈바장', note: '1차' }] },
    { no: 2, day: '2027-01-06', label: '1/6', products: [{ ref: 'idx:0', name: '냉장고장', note: '2차' }] },
  ],
  files: [1, 2].map((no) => ({ key: `d${no}`, no, picture: `/p${no}.png`, label: '' })),
  unknown: ['d1', 'd2'],
  ask: { day: '2027-01-06', label: '1/6', names: '냉장고장', rest: '12/28' },
};
const DONE: OrderSplit = { ...OPEN, mutation_version: 4, base_mutation_version: 3, unknown: [], ask: null };

const LINES = `<div id="erp-items">
  <div class="erp-item-row" data-item-index="0"><div><input data-erp="construction_date" value="2027-01-06"></div></div>
  <div class="erp-item-row" data-item-index="1" data-item-uid="bar"><div><input data-erp="construction_date" value=""></div></div></div>`;

let calls: { url: string; options: RequestInit }[] = [];
const follow = vi.fn();

/** 서버의 답을 차례대로 준다. `null` 은 인터넷이 끊긴 것이다. */
function answer(...replies: ({ status?: number; data?: OrderSplit | null; error?: string } | null)[]): void {
  calls = [];
  vi.stubGlobal('fetch', vi.fn((url: string, options: RequestInit) => {
    calls.push({ url, options });
    const reply = replies.shift();
    if (!reply) return Promise.reject(new TypeError('offline'));
    const { status = 200, data = null, error = null } = reply;
    return Promise.resolve(new Response(JSON.stringify({ success: status < 400, data, error }), { status }));
  }));
}

function openOrder(split: OrderSplit | null): void {
  document.body.innerHTML = `<div data-split-order="7"></div>${LINES}`;
  if (split) need(document, '[data-split-order]').dataset.split = JSON.stringify(split);
  else need(document, '[data-split-order]').remove();
  startSlot();
}

const setDays = (...days: string[]): void => {
  Reflect.set(window, '__erpLastStructuredData', { items: days.map((day) => ({ construction_date: day })) });
};
const notes = (): string[] => textsOf(document, '.spl-note');
const isOpen = (): boolean => document.querySelector('.spl-ask') !== null;

beforeEach(() => {
  document.body.innerHTML = '';
  follow.mockClear();
  Reflect.set(window, 'erpFollowRecordVersion', follow);
  document.addEventListener('click', onPress);
});

afterEach(() => {
  document.removeEventListener('click', onPress);
  vi.unstubAllGlobals();
});

describe('주문을 열 때', () => {
  it('도면이 정해지지 않았으면 경고 줄과 단추만 보인다', () => {
    openOrder(OPEN);
    expect(textOf(document, '.spl-warn span')).toBe('냉장고장 도면이 정해지지 않아 모든 날짜에 도면 2장이 다 보입니다.');
    expect([textOf(document, '[data-spl-ask]'), notes(), document.querySelector('.spl')]).toEqual(['도면 고르기', [], null]);
  });

  it('고를 수 없는 사람에게는 단추가 없다', () => {
    openOrder({ ...OPEN, can_pick: false });
    expect(document.querySelector('[data-spl-ask]')).toBeNull();
  });

  it('정해졌으면 차수 줄과 제품마다 작은 글이 나오고, 날짜를 고치면 그 글을 걷는다', () => {
    openOrder(DONE);
    expect(textsOf(document, '.spl-r')).toEqual(['1차 12/28홈바장시공 전', '2차 1/6냉장고장시공 전']);
    expect(notes()).toEqual(['2차', '1차']);
    expect(document.querySelectorAll('.is-later-round')).toHaveLength(1);
    const field = need<HTMLInputElement>(document, '[data-erp]');
    field.value = '2027-01-09';
    field.dispatchEvent(new Event('change', { bubbles: true }));
    expect([notes(), document.querySelectorAll('.is-later-round').length]).toEqual([['1차'], 0]);
  });

  it('제품 줄을 다시 그려도 작은 글이 다시 붙는다', async () => {
    openOrder(DONE);
    need(document, '#erp-items').innerHTML = LINES;
    await settled();
    expect(notes()).toEqual(['2차', '1차']);
  });

  it('분할시공이 아니면 아무것도 그리지 않는다', () => {
    openOrder(null);
    expect([document.querySelector('[class^="spl"]'), notes()]).toEqual([null, []]);
  });
});

describe('도면 고르기', () => {
  it('고른 도면을 그날 도면으로 저장하고 번호를 이어받아 차수 줄로 바꾼다', async () => {
    answer({ data: OPEN }, { data: DONE });
    openOrder(OPEN);
    await press(document, '[data-spl-ask]');
    expect(textOf(document, '.spl-ask h2')).toBe('1/6에 시공할 냉장고장 도면을 골라 주세요');
    expect(need<HTMLButtonElement>(document, '[data-spl-go]').disabled).toBe(true);
    await press(document, '[data-spl-pick="d1"]');
    expect(textsOf(document, '.spl-ask .spl-t')).toEqual(['1/6', '12/28']);
    await press(document, '[data-spl-go]');
    const { url, options } = calls[1] ?? { url: '', options: {} };
    expect([url, options.body, new Headers(options.headers).get('If-Match')]).toEqual(['/api/orders/7/split/drawings', '{"day":"2027-01-06","keys":["d1"]}', '3']);
    expect(follow).toHaveBeenCalledWith(7, { base_mutation_version: 3, mutation_version: 4 });
    expect([isOpen(), document.querySelector('.spl-warn'), textsOf(document, '.spl-r').length]).toEqual([false, null, 2]);
  });

  it('다시 누르면 고른 것을 무르고, 나중에 고르면 저장하지 않는다', async () => {
    answer({ data: OPEN });
    openOrder(OPEN);
    await press(document, '[data-spl-ask]');
    await press(document, '[data-spl-pick="d1"]');
    await press(document, '[data-spl-pick="d1"]');
    expect(need<HTMLButtonElement>(document, '[data-spl-go]').disabled).toBe(true);
    await press(document, '[data-spl-later]');
    expect([isOpen(), calls.length, document.querySelectorAll('.spl-warn').length]).toEqual([false, 1, 1]);
  });

  it('그사이 주문이 바뀌었으면 새 번호로 다시 고르게 한다', async () => {
    answer({ data: OPEN }, { status: 409, error: '그사이 주문이 바뀌었습니다.' }, { data: { ...OPEN, mutation_version: 9 } }, { data: DONE });
    openOrder(OPEN);
    await press(document, '[data-spl-ask]');
    await press(document, '[data-spl-pick="d2"]');
    await press(document, '[data-spl-go]');
    expect(textOf(document, '.spl-ask__error')).toBe('그사이 주문이 바뀌었습니다.');
    await press(document, '[data-spl-go]');
    expect([new Headers(calls[3]?.options.headers).get('If-Match'), isOpen()]).toEqual(['9', false]);
  });

  it('물을 날이 더 있으면 저장한 뒤 이어서 묻는다', async () => {
    const next: OrderSplit = { ...OPEN, mutation_version: 4, ask: { day: '2026-12-28', label: '12/28', names: '홈바장', rest: '' } };
    answer({ data: OPEN }, { data: next }, { data: { ...DONE, mutation_version: 5 } });
    openOrder(OPEN);
    await press(document, '[data-spl-ask]');
    await press(document, '[data-spl-pick="d1"]');
    await press(document, '[data-spl-go]');
    expect([textOf(document, '.spl-ask h2'), document.querySelectorAll('[aria-pressed="true"]').length]).toEqual(['12/28에 시공할 홈바장 도면을 골라 주세요', 0]);
    await press(document, '[data-spl-pick="d2"]');
    await press(document, '[data-spl-go]');
    expect([isOpen(), calls.length, document.querySelector('.spl-warn')]).toEqual([false, 3, null]);
  });

  it('저장이 오래 걸려도 나중으로 미룰 수 있고, 뒤늦게 저장되면 화면이 따라간다', async () => {
    answer({ data: OPEN });
    openOrder(OPEN);
    await press(document, '[data-spl-ask]');
    let reply: (response: Response) => void = () => undefined;
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>((resolve) => { reply = resolve; })));
    await press(document, '[data-spl-pick="d1"]');
    await press(document, '[data-spl-go]');
    await press(document, '[data-spl-later]');
    expect(isOpen()).toBe(false);
    reply(new Response(JSON.stringify({ success: true, data: DONE })));
    await settled();
    expect([follow.mock.calls.length, document.querySelector('.spl-warn')]).toEqual([1, null]);
  });

  it('저장하지 못하면 까닭을 보여 주고 고른 것을 그대로 둔다', async () => {
    answer({ data: OPEN }, null);
    openOrder(OPEN);
    await press(document, '[data-spl-ask]');
    await press(document, '[data-spl-pick="d1"]');
    await press(document, '[data-spl-go]');
    expect(textOf(document, '.spl-ask__error')).toContain('인터넷 연결이 끊겨');
    expect(document.querySelectorAll('[aria-pressed="true"]')).toHaveLength(1);
    await press(document, '[data-spl-later]');
  });
});

describe('저장한 뒤', () => {
  it('고르거나 미룰 때까지 떠나지 않고 기다린다', async () => {
    answer({ data: OPEN });
    setDays('2027-01-06', '');
    const left = vi.fn();
    void askAfterSave(7).then(left);
    await settled();
    expect([isOpen(), left.mock.calls.length]).toEqual([true, 0]);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    await settled();
    expect([isOpen(), left.mock.calls.length]).toEqual([false, 1]);
  });

  it('시공일이 모두 같으면 서버에 묻지도 않는다', async () => {
    answer();
    setDays('', '');
    await askAfterSave(7);
    expect([calls.length, isOpen()]).toEqual([0, false]);
  });

  it.each([
    ['분할시공이 아닐 때', { data: null }], ['다 정해졌을 때', { data: DONE }],
    ['고를 수 없는 사람일 때', { data: { ...OPEN, can_pick: false } }],
  ])('%s 묻지 않는다', async (_name, reply) => {
    answer(reply);
    setDays('2027-01-06', '');
    await askAfterSave(7);
    expect(isOpen()).toBe(false);
  });

  it('도면을 읽지 못하면 막지 않고 지나간다', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    answer(null);
    setDays('2027-01-06', '');
    await askAfterSave(7);
    expect([isOpen(), warn.mock.calls.length]).toEqual([false, 1]);
    warn.mockRestore();
  });
});
