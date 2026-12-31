/** 도면 카드의 '제품 미정'을 누르면 열리는, 제품을 고르는 창. */
import { beforeEach, describe, expect, it, onTestFinished, vi } from 'vitest';
import { startItemPick } from '../../../frontend/drawing_base/item_pick/dialog';
import { need, press, textOf, textsOf } from '../support/screen';

const LINK = {
  items: [{ ref: 'r1', name: '붙박이장' }, { ref: 'r2', name: '신발장', day: '1/6(수)' }],
  files: { 'k/1.jpg': ['r1'], 'k/2.pdf': [] },
};
const FILES = [{ key: 'k/1.jpg', filename: '하나.jpg' }, { key: 'k/2.pdf', filename: '둘.pdf' }];

const sent: [string, RequestInit][] = [];
let answer: object = { success: true };
const shown = vi.fn();
const reload = vi.fn();

const tag = (key: string, number: number): string => `<button data-dip data-order-id="7" data-key="${key}" data-number="${number}" data-mutation-version="4"></button>`;
const open = (key: string): void => { void press(document, `[data-key="${key}"]`); };
const pick = (ref: string): void => { void press(document, `[data-dip-item="${ref}"]`); };
const save = (): HTMLButtonElement => need<HTMLButtonElement>(document, '[data-dip-save]');
const on = (): string[] => textsOf(document, '.dip-chip.is-on');

startItemPick();

beforeEach(() => {
  sent.length = 0;
  answer = { success: true };
  shown.mockClear();
  reload.mockClear();
  vi.stubGlobal('bootstrap', { Modal: { getOrCreateInstance: () => ({ show: shown }) } });
  vi.spyOn(window.location, 'reload').mockImplementation(reload);
  vi.stubGlobal('fetch', async (url: string, options: RequestInit) => {
    sent.push([url, options]);
    return new Response(JSON.stringify(answer));
  });
  document.body.innerHTML = `<script type="application/json" id="erp-drawing-workbench-config">${JSON.stringify({ order_id: 7, drawing_files: FILES, item_link: LINK })}</script>${tag('k/1.jpg', 1)}${tag('k/2.pdf', 2)}`;
  onTestFinished(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });
});

describe('제품 고르기 창', () => {
  it('도면을 크게 보이고, 이미 아는 제품을 골라 둔다', () => {
    open('k/1.jpg');
    expect(shown).toHaveBeenCalledTimes(1);
    expect(textOf(document, '.modal-title')).toBe('도면 1 · 어느 제품 도면인가요?');
    expect(need<HTMLImageElement>(document, '.dip-picture').getAttribute('src')).toBe('/api/files/view/k/1.jpg');
    expect(textsOf(document, '.dip-chip')).toEqual(['붙박이장', '신발장 시공 1/6(수)']);
    expect(on()).toEqual(['붙박이장']);
  });

  it('그림이 아니면 여는 단추를 보이고, 고르기 전에는 저장할 수 없다', () => {
    open('k/2.pdf');
    expect(textOf(document, '.dip-picture a')).toBe('도면 열어 보기');
    expect([on(), save().disabled]).toEqual([[], true]);
    pick('r2');
    expect([on(), save().disabled]).toEqual([['신발장 시공 1/6(수)'], false]);
    pick('r2');
    expect(save().disabled).toBe(true);
  });

  it('고른 제품을 보던 판 번호와 함께 보내고 화면을 새로 읽는다', async () => {
    open('k/2.pdf');
    pick('r1');
    pick('r2');
    save().click();
    await vi.waitFor(() => expect(reload).toHaveBeenCalled());
    const [url, options] = sent[0] ?? [];
    expect(url).toBe('/api/orders/7/drawing/files/item');
    expect(JSON.parse(String(options?.body))).toEqual({ key: 'k/2.pdf', items: ['r1', 'r2'] });
    expect((options?.headers as Record<string, string>)['If-Match']).toBe('4');
  });

  it('저장하지 못하면 까닭을 보이고 다시 누를 수 있다', async () => {
    answer = { success: false, error: '그사이 주문이 바뀌었습니다.' };
    open('k/1.jpg');
    save().click();
    expect(save().disabled).toBe(true);
    await vi.waitFor(() => expect(textOf(document, '[role="alert"]')).toBe('그사이 주문이 바뀌었습니다.'));
    expect([save().disabled, reload.mock.calls.length]).toEqual([false, 0]);
    open('k/2.pdf');
    expect(document.querySelector('[role="alert"]')).toBeNull();
  });
});
