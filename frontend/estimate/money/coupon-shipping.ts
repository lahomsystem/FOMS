/** 쿠폰과 배송비를 고치면 금액을 다시 셈한다. */

import { getEstimates } from '../state';
import { calculateEstimate } from './show-current';
import { calculateTotalEstimates } from './show-total';

/** 적는 동안에는 잠깐 기다렸다가 셈한다. */
const TYPING_MS = 100;
/** 화면을 열고 구성품 줄과 제품 목록이 들어올 틈을 둔다. */
const FIRST_MS = 500;

function recalculateTotals(): void {
  if (getEstimates().length) calculateTotalEstimates();
}

function recalculate(): void {
  calculateEstimate();
  recalculateTotals();
}

export function startCouponAndShipping(): void {
  const shippingCost = document.getElementById('shippingCost');
  shippingCost?.addEventListener('input', recalculateTotals);
  shippingCost?.addEventListener('change', recalculateTotals);
  document.getElementById('shippingIncluded')?.addEventListener('change', recalculateTotals);

  const coupon = document.getElementById('globalCouponValue');
  if (!coupon) {
    console.error('쿠폰 입력 필드를 찾을 수 없습니다!');
    return;
  }
  coupon.addEventListener('input', () => setTimeout(recalculate, TYPING_MS));
  coupon.addEventListener('change', recalculate);
  coupon.addEventListener('blur', recalculate);
  setTimeout(recalculate, FIRST_MS);
}
