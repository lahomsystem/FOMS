/** 견적 옆에 작게 보여 주는 제품 단가 글. */

import { formatNumber, numberOrZero } from '../base/numbers';
import type { BaseComponent, EstimateItem, Id, Product, SavedEstimate, UnitPrices } from '../base/types';
import { findProduct } from './find-product';

type Products = readonly (Product | null)[] | null | undefined;
type ProductKeys = Pick<BaseComponent, 'productId' | 'product_id'>;

export interface UnitPriceSummary {
  lines: string[];
  isEmpty: boolean;
}

function meterText(prices: UnitPrices): string | null {
  const price = numberOrZero(prices.price_1m);
  return price > 0 ? `1m ${formatNumber(price)}원` : null;
}

function thirtyText(prices: UnitPrices): string | null {
  const price30 = numberOrZero(prices.price_30cm);
  const price1 = numberOrZero(prices.price_1cm);
  return price30 > 0 && price1 > 0 ? `30cm ${formatNumber(price30)}원 / 1cm ${formatNumber(price1)}원` : null;
}

function catalogText(product: Product | null): string | null {
  if (!product) return null;
  const type = String(product.pricing_type || '');
  if (type === '1m') return meterText(product);
  if (type === '30cm') return thirtyText(product);
  return thirtyText(product) ?? meterText(product);
}

function manualText(prices: UnitPrices): string | null {
  return prices.pricing_type === '1m' ? meterText(prices) : thirtyText(prices);
}

function productIdOf(holder: ProductKeys): Id | null | undefined {
  return holder.productId != null && holder.productId !== '' ? holder.productId : holder.product_id;
}

/** 직접 적은 단가가 비었으면 고른 제품의 단가를 보여 준다. */
function componentText(component: BaseComponent | null, products: Products): string | null {
  if (!component) return null;
  const written = component.mode === 'manual' && component.manualPricing ? manualText(component.manualPricing) : null;
  return written ?? catalogText(findProduct(products, productIdOf(component)));
}

function summaryOf(lines: string[]): UnitPriceSummary {
  return { lines, isEmpty: lines.length === 0 };
}

/** 구성품을 나누어 적기 전에 저장한 견적은 제품 하나짜리로 본다. */
function componentsOf(estimate: EstimateItem | null): readonly (BaseComponent | null)[] {
  if (!estimate) return [];
  if (estimate.baseComponents?.length) return estimate.baseComponents;
  const productId = productIdOf(estimate);
  return productId ? [{ productId }] : [];
}

export function deriveUnitPriceSummaryFromBaseComponents(
  components: readonly (BaseComponent | null)[] | null | undefined,
  products: Products,
): UnitPriceSummary {
  const lines = (components || []).map((component) => componentText(component, products));
  return summaryOf(lines.filter((line): line is string => line !== null));
}

export function deriveEstimateUnitPriceSummary(estimate: EstimateItem | null, products: Products): UnitPriceSummary {
  return deriveUnitPriceSummaryFromBaseComponents(componentsOf(estimate), products);
}

export function deriveSavedEstimateUnitSummary(saved: SavedEstimate | null, products: Products): UnitPriceSummary {
  const estimates = saved?.estimate_data?.estimates;
  if (!Array.isArray(estimates)) return summaryOf([]);
  return summaryOf(estimates.flatMap((estimate) => deriveEstimateUnitPriceSummary(estimate, products).lines));
}
