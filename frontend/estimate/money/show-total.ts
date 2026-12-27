/** 견적 여러 개를 더한 금액을 화면에 보여 준다. */

import { formatNumber } from '../base/numbers';
import type { EstimateItem, OptionRow } from '../base/types';
import { collectNotes } from '../form/notes';
import { getEditingEstimateId, getEstimates } from '../state';
import { getCouponValue, showCouponInfo, showFinalPrice } from './coupon';
import { computeTotals, type EstimateTotals } from './totals';

export function setText(id: string, text: string): void {
  document.getElementById(id)!.textContent = text;
}

/** 견적 결과 칸의 금액과 내역을 비운다. 쿠폰 글과 비고는 그대로 둔다. */
export function clearSummary(): void {
  for (const id of ['totalBasePrice', 'totalAdditionalPrice', 'totalPrice', 'finalPrice']) setText(id, '0원');
  for (const id of ['baseEstimateDetail', 'additionalOptionsDetail']) setText(id, '');
}

function baseDetail(estimates: readonly EstimateItem[]): string {
  return estimates.map(({ productName, widthMm }) => `${productName} ${formatNumber(Number(widthMm))}mm`).join(', ');
}

export function amountOf({ price, quantity }: OptionRow): number {
  return Number(price || 0) * Number(quantity || 1);
}

/** 이름이 같은 옵션은 한 줄로 합쳐 보여 준다. */
function optionsDetail(estimates: readonly EstimateItem[]): string {
  const byName = new Map<OptionRow['name'], { quantity: number; amount: number }>();
  for (const option of estimates.flatMap((estimate) => estimate.options || [])) {
    // 옛 견적의 수량이 글이면 더하지 않고 이어 붙은 채로 보인다. 지금 화면이 그렇게 보여 주고 있어 숫자로 바꾸지 않는다.
    const quantity = (option.quantity || 0) as number;
    const amount = amountOf(option);
    const before = byName.get(option.name);
    if (before) {
      before.quantity += quantity;
      before.amount += amount;
    } else {
      byName.set(option.name, { quantity, amount });
    }
  }
  return Array.from(byName, ([name, sum]) => `${name} × ${sum.quantity} (${formatNumber(sum.amount)}원)`).join(', ');
}

function showNotes(): void {
  const section = document.getElementById('notesDisplaySection');
  const text = document.getElementById('notesDisplay');
  const notes = collectNotes();
  if (!section) return;
  const shown = !!notes && !!text;
  if (shown) text.textContent = notes;
  section.style.display = shown ? 'block' : 'none';
}

/** 견적 결과 칸. */
function showSummary(totals: EstimateTotals, coupon: number, estimates: readonly EstimateItem[]): void {
  setText('totalBasePrice', `${formatNumber(totals.totalBasePrice)}원`);
  setText('totalAdditionalPrice', `${formatNumber(totals.totalAdditionalPrice)}원`);
  setText('totalPrice', `${formatNumber(totals.totalPrice)}원`);
  showFinalPrice('finalPrice', totals.finalPrice);
  showCouponInfo('couponInfo', coupon, '원 할인');
  setText('baseEstimateDetail', baseDetail(estimates));
  setText('additionalOptionsDetail', optionsDetail(estimates));
  showNotes();
}

/** 견적 목록 아래의 전체 합계 칸. */
function showOverall(totals: EstimateTotals, coupon: number): void {
  const section = document.getElementById('totalEstimatesSummary');
  if (section) section.style.display = 'block';
  setText('totalAllBasePrice', `${formatNumber(totals.totalBasePrice)}원`);
  setText('totalAllAdditionalPrice', `${formatNumber(totals.totalAdditionalPrice)}원`);
  const totalPrice = document.getElementById('totalAllPrice');
  if (totalPrice) totalPrice.textContent = `${formatNumber(totals.totalPrice)}원`;
  showFinalPrice('totalAllFinalPrice', totals.finalPrice);
  showCouponInfo('totalAllCouponInfo', coupon, '할인(쿠폰적용)');
}

function shippingCost(): number {
  const input = document.querySelector<HTMLInputElement>('#shippingCost');
  return input ? parseFloat(input.value.replace(/,/g, '')) || 0 : 0;
}

export function calculateTotalEstimates(): void {
  const estimates = getEstimates();
  if (!estimates.length) {
    clearSummary();
    return;
  }
  const coupon = getCouponValue();
  const included = document.querySelector<HTMLInputElement>('#shippingIncluded')?.checked ?? true;
  const totals = computeTotals(estimates, coupon, shippingCost(), included);
  // 견적 하나를 고치는 동안 견적 결과 칸에는 그 견적의 금액이 보인다.
  if (!getEditingEstimateId()) showSummary(totals, coupon, estimates);
  showOverall(totals, coupon);
}
