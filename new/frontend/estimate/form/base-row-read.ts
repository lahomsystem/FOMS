/** 구성품 줄에 적은 값 읽기. */

import { computeAutoPrice1cmFrom30cm, formatPrice, parsePrice } from '../base/numbers';
import type { BaseComponent } from '../base/types';
import { resolveBaseWidthFromInput } from '../base/width-text';

export function baseRows(): HTMLElement[] {
  return Array.from(document.querySelectorAll<HTMLElement>('#baseComponentsContainer .base-component-row'));
}

function valueOf(root: Element, selector: string): string {
  return root.querySelector<HTMLInputElement | HTMLSelectElement>(selector)?.value ?? '';
}

/** 추가금 한 줄에 적은 이름과 금액. */
export function readFee(item: Element): { name: string; amount: number } {
  return {
    name: valueOf(item, '.base-additional-fee-name').trim(),
    amount: parsePrice(valueOf(item, '.base-additional-fee-amount')),
  };
}

/** 30cm 단가에서 낸 1cm 단가를 칸에 적고, 두 단가를 돌려준다. */
export function fillPrice1(row: Element): { price30: number; price1: number } {
  const price30 = parsePrice(valueOf(row, '.base-manual-price30'));
  const price1 = computeAutoPrice1cmFrom30cm(price30);
  const field = row.querySelector<HTMLInputElement>('.base-manual-price1');
  if (field) field.value = formatPrice(String(price1)) || '0';
  return { price30, price1 };
}

function readManual(row: Element): Pick<BaseComponent, 'manualName' | 'manualPricing'> {
  const manualName = valueOf(row, '.base-manual-name').trim();
  if (valueOf(row, '.base-manual-pricing-type') === '1m') {
    return { manualName, manualPricing: { pricing_type: '1m', price_1m: parsePrice(valueOf(row, '.base-manual-price1m')) } };
  }
  const { price30, price1 } = fillPrice1(row);
  return { manualName, manualPricing: { pricing_type: '30cm', price_30cm: price30, price_1cm: price1 } };
}

/** '직접' 줄에서는 숨은 칸에 남은 제품을 읽지 않는다. 읽으면 제품값까지 더해진다. */
function readProductId(row: Element, mode: string): number | null {
  const select = row.querySelector<HTMLSelectElement>('.base-product-select');
  if (mode === 'direct' || !select) return null;
  // 제품 목록을 기다리는 칸은 비어 보여도 고르려던 제품이 있다.
  return Number(select.value || select.dataset.waitingProductId) || null;
}

function readBaseRow(row: HTMLElement): BaseComponent {
  const mode = row.dataset.mode || 'select';
  const { widthInput, widthMm } = resolveBaseWidthFromInput(valueOf(row, '.base-width-input'));
  const additionalFees = Array.from(row.querySelectorAll('.base-additional-fee-item'), readFee)
    .filter(({ name, amount }) => name || amount > 0);
  const common = { mode, widthInput, widthMm, additionalFees };
  return mode === 'manual' ? { ...common, ...readManual(row) } : { ...common, productId: readProductId(row, mode) };
}

export function readBaseRows(): BaseComponent[] {
  return baseRows().map(readBaseRow);
}
