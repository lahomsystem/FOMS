/** 견적 여러 개의 합. 쿠폰은 합에서 한 번만 빼고, 운임은 받을 돈에만 더한다. */

import { finiteOrZero } from '../base/numbers';
import type { EstimateItem } from '../base/types';

export interface EstimateTotals {
  totalBasePrice: number;
  totalAdditionalPrice: number;
  totalPrice: number;
  totalEstimate: number;
  finalPrice: number;
}

/** 운임을 넣을지 말하지 않으면 넣는다. */
export function computeTotals(
  estimates: readonly (Pick<EstimateItem, 'basePrice' | 'additionalPrice'> | null)[] | null,
  couponValue: unknown,
  shippingCost: unknown,
  shippingIncluded?: unknown,
): EstimateTotals {
  let totalBasePrice = 0;
  let totalAdditionalPrice = 0;
  for (const estimate of estimates || []) {
    totalBasePrice += finiteOrZero(estimate?.basePrice);
    totalAdditionalPrice += finiteOrZero(estimate?.additionalPrice);
  }
  const totalPrice = totalBasePrice + totalAdditionalPrice;
  const totalEstimate = Math.max(0, totalPrice - finiteOrZero(couponValue));
  const finalPrice = shippingIncluded === false ? totalEstimate : totalEstimate + finiteOrZero(shippingCost);
  return { totalBasePrice, totalAdditionalPrice, totalPrice, totalEstimate, finalPrice };
}
