/** 쿠폰 할인 금액 읽기와, 총견적 · 쿠폰 글을 금액에 맞춰 보여 주기. */

import { formatNumber } from '../base/numbers';

export const DEFAULT_COUPON = 11000;

/** 비운 칸은 할인이 없는 것이다. 처음 값으로 되돌리면 화면에 보이는 금액과 빼는 금액이 달라진다. */
export function getCouponValue(): number {
  const input = document.querySelector<HTMLInputElement>('#globalCouponValue');
  if (!input) {
    console.warn('쿠폰 입력 필드를 찾을 수 없습니다. 기본값 사용:', DEFAULT_COUPON);
    return DEFAULT_COUPON;
  }
  if (!input.value) return 0;
  // 쉼표를 먼저 빼지 않으면 '11,000' 을 11 로 읽는다.
  const coupon = parseInt(input.value.replace(/,/g, ''), 10);
  if (Number.isNaN(coupon) || coupon < 0) {
    console.warn('잘못된 쿠폰 값:', input.value, '→ 0원 처리');
    return 0;
  }
  return coupon;
}

export function applyFinalPriceStyle(element: HTMLElement | null): void {
  if (!element) return;
  Object.assign(element.style, { fontSize: '2.4rem', fontWeight: '900', color: '#0d6efd', lineHeight: '1.1' });
  element.className = 'final-price-display mb-2';
}

export function applyCouponDiscountStyle(element: HTMLElement | null, hasDiscount: boolean): void {
  if (!element) return;
  Object.assign(element.style, hasDiscount ? { color: '#dc3545', fontWeight: '700' } : { color: '#6c757d', fontWeight: '400' });
  element.className = hasDiscount ? 'coupon-discount' : 'text-muted';
}

export function showFinalPrice(id: string, price: number): void {
  const element = document.getElementById(id);
  if (!element) return;
  element.textContent = `${formatNumber(price)}원`;
  applyFinalPriceStyle(element);
}

/** `ending` 은 할인 금액 뒤에 붙는 글이다. */
export function showCouponInfo(id: string, coupon: number, ending: string): void {
  const element = document.getElementById(id);
  if (!element) return;
  element.textContent = coupon > 0 ? `${formatNumber(coupon)}${ending}` : '쿠폰가 미적용';
  applyCouponDiscountStyle(element, coupon > 0);
}
