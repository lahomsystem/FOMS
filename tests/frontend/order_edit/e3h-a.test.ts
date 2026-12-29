/** PC 주문서: 결제 확인 단추를 누르는 일과, 숨겨 둔 줄을 스크립트가 켜는 일. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { showRestoreBanner } from '../../../frontend/order_edit/autosave/resume';
import { erpRecalcItemsTotal } from '../../../frontend/order_edit/shared/amount-fields';
import { erpSetDraftBanner } from '../../../frontend/order_edit/shared/order-id';

const toggle = vi.hoisted(() => vi.fn());
vi.mock('../../../frontend/order_edit/shared/payment-toggle', async (load) => ({ ...await load<object>(), erpTogglePayment: toggle }));

const HIDDEN = 'order-tab-start-hidden';
const byId = (id: string): HTMLElement => document.getElementById(id)!;
const seen = (id: string): boolean => !byId(id).classList.contains(HIDDEN) && byId(id).style.display !== 'none';

beforeEach(() => toggle.mockClear());
afterEach(() => { document.body.innerHTML = ''; });

describe('결제 확인 단추', () => {
  it('누른 단추와 종류를 넘기고, 묶음이 다시 돌아도 한 번만 바꾼다', async () => {
    const load = async (): Promise<void> => {
      vi.resetModules();
      await import('../../../frontend/order_edit/main');
    };
    vi.stubGlobal('fetch', async () => new Response('{}'));
    await load();
    await load();
    document.body.innerHTML = `
      <button id="deposit" data-payment-type="deposit" data-payment-toggle="deposit"><img id="coin"></button>
      <button id="balance" data-payment-type="balance" data-payment-toggle="balance"></button>
      <button id="locked" data-payment-type="deposit" aria-disabled="true"></button>`;
    byId('coin').click();
    expect(toggle.mock.calls).toEqual([[byId('deposit'), 'deposit']]);
    byId('balance').click();
    byId('locked').click();
    expect(toggle.mock.calls).toEqual([[byId('deposit'), 'deposit'], [byId('balance'), 'balance']]);
    vi.unstubAllGlobals();
  });
});

describe('숨겨 둔 줄 켜기', () => {
  it('새 주문의 번호가 정해지면 안내 띠와 단추를 켜고, 번호가 없으면 띠를 끈다', () => {
    document.body.innerHTML = `<div id="erp-draft-banner" class="${HIDDEN}"><b id="erp-draft-order-id"></b><a id="erp-draft-edit-link" class="${HIDDEN}"></a></div>`;
    erpSetDraftBanner(0);
    expect([seen('erp-draft-banner'), seen('erp-draft-edit-link')]).toEqual([false, false]);
    erpSetDraftBanner(7);
    expect([seen('erp-draft-banner'), seen('erp-draft-edit-link')]).toEqual([true, true]);
    erpSetDraftBanner(0);
    expect(seen('erp-draft-banner')).toBe(false);
  });

  it('쓰던 내용이 있으면 이어쓰기 띠를 켠다', () => {
    document.body.innerHTML = `<div id="erp-restore-banner" class="${HIDDEN}"></div>`;
    showRestoreBanner('local', { timeText: '방금' } as Parameters<typeof showRestoreBanner>[1]);
    expect(seen('erp-restore-banner')).toBe(true);
  });

  it('품목 금액이 있을 때만 할인 상자를 켠다', () => {
    const price = (value: string): void => {
      byId('erp-items').innerHTML = `<input data-erp="price" value="${value}">`;
    };
    document.body.innerHTML = `<div id="erp-items"></div><b id="erp-items-total"></b><div id="erp-discount-section" class="${HIDDEN}"></div>`;
    erpRecalcItemsTotal();
    expect(seen('erp-discount-section')).toBe(false);
    price('1,000');
    erpRecalcItemsTotal();
    expect(seen('erp-discount-section')).toBe(true);
    byId('erp-items').innerHTML = '';
    erpRecalcItemsTotal();
    expect(seen('erp-discount-section')).toBe(false);
  });

  it('추가 항목 줄은 PC 에서 늘 보이고, 폰에서만 품목 금액이 없으면 숨는다', () => {
    const hiddenAt = (kind: string, price: string): boolean => {
      document.body.innerHTML = `<div id="erp-items"><input data-erp="price" value="${price}"></div><b id="erp-items-total"></b><div id="erp-extra-items" class="order-extras ${kind}"></div>`;
      erpRecalcItemsTotal();
      return byId('erp-extra-items').hidden === true;
    };
    expect([hiddenAt('', ''), hiddenAt('', '1,000')]).toEqual([false, false]);
    expect([hiddenAt('order-extras--mobile', ''), hiddenAt('order-extras--mobile', '1,000')]).toEqual([true, false]);
  });
});
