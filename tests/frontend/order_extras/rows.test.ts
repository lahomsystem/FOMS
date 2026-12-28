import { beforeEach, describe, expect, it, vi } from 'vitest';
import { linesAfterFirst, storedText } from '../../../frontend/order_extras/lines';
import { startPresets } from '../../../frontend/order_extras/presets';
import { extraItems, put, startRows } from '../../../frontend/order_extras/rows';

const PAGE = `<div id="form">
  <input id="erp-free-input-text"><input id="erp-free-input-amount">
  <div id="erp-extra-items"><div class="order-extras__rows"></div>
    <button data-extras-presets hidden></button><button data-extras-add></button>
    <div class="order-extras__menu" hidden></div></div></div>`;

const $ = <T extends Element = HTMLInputElement>(selector: string): T => document.querySelector(selector) as unknown as T;
const rows = (): number => $('.order-extras__rows').children.length;
const settle = (): Promise<void> => new Promise((done) => { setTimeout(done); });

function serve(items: unknown[], canEdit: boolean): ReturnType<typeof vi.fn> {
  const fetched = vi.fn(async (_url: string, init?: RequestInit) => {
    const sent = init?.body ? JSON.parse(String(init.body)) : { items, version: 3 };
    return { json: async () => ({ success: true, data: { ...sent, can_edit: canEdit } }) };
  });
  vi.stubGlobal('fetch', fetched);
  return fetched;
}

beforeEach(() => {
  document.body.innerHTML = PAGE;
  startRows($('#erp-extra-items'));
});

describe('저장된 글과 줄', () => {
  it('둘째 줄부터 읽고, 그대로 다시 적는다', () => {
    const stored = '배송비 : 30,000\n운임비 : 50,000\n20,000원\n사다리차';
    expect(linesAfterFirst(stored)).toEqual([
      { label: '운임비', amount: 50000 }, { label: '', amount: 20000 }, { label: '사다리차', amount: 0 },
    ]);
    expect(storedText(linesAfterFirst(stored))).toBe('운임비 : 50,000\n20,000원\n사다리차');
  });

  it('이름의 쌍점은 빈칸으로 바꾸고, 빈 줄은 뺀다', () => {
    expect(storedText([{ label: '1층: 2호', amount: 1000 }, { label: ' ', amount: 0 }])).toBe('1층 2호 : 1,000');
  });
});

describe('추가 항목 줄', () => {
  it('채우고 합치고 지운다', () => {
    extraItems.fill('배송비 : 30,000\n운임비 : 50,000\n사다리차 : 70,000');
    expect([rows(), extraItems.total()]).toEqual([2, 120000]);
    const heard = vi.fn();
    $('#form').addEventListener('input', heard);
    $<HTMLButtonElement>('.order-extras__remove').click();
    expect(heard).toHaveBeenCalledTimes(1);
    expect(extraItems.text()).toBe('사다리차 : 70,000');
    extraItems.fill('');
    expect([rows(), extraItems.text(), extraItems.total()]).toEqual([0, '', 0]);
  });

  it('금액을 치면 쉼표를 붙이고 잔금을 다시 셈한다', () => {
    const recount = vi.fn();
    vi.stubGlobal('erpCalculateRemaining', recount);
    $<HTMLButtonElement>('[data-extras-add]').click();
    const amount = $('.order-extras__cell--amount');
    amount.value = '50000';
    amount.dispatchEvent(new Event('input', { bubbles: true }));
    expect(amount.value).toBe('50,000원');
    expect(recount).toHaveBeenCalled();
  });

  it('고른 프리셋은 빈 첫 줄부터 채운다', () => {
    put({ label: '운임비', amount: 50000 });
    put({ label: '사다리차', amount: 0 });
    expect([$('#erp-free-input-text').value, $('#erp-free-input-amount').value]).toEqual(['운임비', '50,000원']);
    expect([rows(), extraItems.text()]).toEqual([1, '사다리차']);
  });
});

describe('프리셋', () => {
  it('직원은 고르기만 하고, 고를 것이 없으면 단추가 없다', async () => {
    serve([], false);
    startPresets($('#erp-extra-items'));
    await settle();
    expect($('[data-extras-presets]').hidden).toBe(true);
    serve([{ label: '운임비', amount: 50000 }], false);
    startPresets($('#erp-extra-items'));
    await settle();
    expect($('[data-extras-presets]').hidden).toBe(false);
    expect(document.querySelectorAll('.order-extras__maker, .order-extras__menu .order-extras__remove').length).toBe(0);
  });

  it('관리자는 만들 수 있고, 만들며 적은 글은 주문을 고친 것으로 치지 않는다', async () => {
    const fetched = serve([], true);
    startPresets($('#erp-extra-items'));
    await settle();
    const heard = vi.fn();
    $('#form').addEventListener('input', heard);
    const label = $('.order-extras__maker input');
    label.value = '운임비';
    label.dispatchEvent(new Event('input', { bubbles: true }));
    $<HTMLButtonElement>('.order-extras__maker button').click();
    await settle();
    expect(heard).not.toHaveBeenCalled();
    expect(JSON.parse(String(fetched.mock.calls[1]?.[1]?.body))).toEqual({ items: [{ label: '운임비', amount: 0 }], version: 3 });
    expect($('.order-extras__pick').textContent).toBe('운임비');
  });
});
