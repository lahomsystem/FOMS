/** 지금 적고 있는 견적 한 개를 셈해 보여 주고, 견적 목록에 담을 모양으로 모은다. */

import { html, setHtml } from '../../shell/html';
import { formatNumber } from '../base/numbers';
import type { BaseComponent, EstimateItem } from '../base/types';
import { readBaseRows } from '../form/base-rows';
import { collectNotes } from '../form/notes';
import { readOptionRows } from '../form/option-rows';
import { getEditingEstimateId, getEstimates, getProducts } from '../state';
import { getCouponValue, showCouponInfo, showFinalPrice } from './coupon';
import { computeEstimateMath, type EstimateMath } from './estimate-math';
import { clearSummary, setText } from './show-total';
import { deriveUnitPriceSummaryFromBaseComponents } from './unit-price';
import { fillElementWithLines } from './unit-price-view';

/** 가로를 숫자로 읽지 못하면 까닭을 알리고 null 을 준다. */
function mathOf(components: readonly BaseComponent[]): EstimateMath | null {
  const optionRows = readOptionRows();
  try {
    return computeEstimateMath(components, getProducts(), optionRows);
  } catch (error) {
    console.error(error);
    alert((error as Error).message || String(error));
    return null;
  }
}

function clearCurrent(): void {
  showBaseSection(false);
  clearSummary();
  const unitPrice = document.getElementById('currentQuoteUnitPriceMeta');
  if (!unitPrice) return;
  unitPrice.textContent = '';
  unitPrice.classList.add('text-muted');
}

function showBaseSection(shown: boolean): void {
  document.getElementById('baseEstimateSection')!.style.display = shown ? 'block' : 'none';
}

/** 담을 것이 없으면 '견적 추가'를, 담아 둔 견적도 없으면 '견적 저장'까지 감춘다. */
function showButtons(hasPrice: boolean): void {
  const add = document.getElementById('addEstimateBtn')!;
  const save = document.getElementById('saveEstimateBtn')!;
  if (getEditingEstimateId()) {
    add.style.display = 'block';
    return;
  }
  add.style.display = hasPrice ? 'block' : 'none';
  if (hasPrice) {
    setHtml(add, html`<i class="fas fa-plus"></i> 견적 추가`);
    save.style.display = 'block';
  } else if (!getEstimates().length) {
    save.style.display = 'none';
  }
}

function showCurrent(math: EstimateMath, components: readonly BaseComponent[]): void {
  const { basePriceCalculate: basePrice, additionalPrice, totalPriceCalculate: totalPrice } = math;
  const coupon = getCouponValue();
  setText('baseEstimateDetail', math.baseEstimateDetail);
  setText('additionalOptionsDetail', math.additionalOptionsDetail);
  showBaseSection(true);
  setText('basePriceDisplay', `${formatNumber(basePrice)}원`);
  setText('totalBasePrice', `${formatNumber(basePrice)}원`);
  setText('totalAdditionalPrice', `${formatNumber(additionalPrice)}원`);
  setText('totalPrice', `${formatNumber(totalPrice)}원`);
  const unitPrices = deriveUnitPriceSummaryFromBaseComponents(components, getProducts());
  fillElementWithLines(document.getElementById('currentQuoteUnitPriceMeta'), unitPrices);
  showFinalPrice('finalPrice', Math.max(0, totalPrice - coupon));
  showCouponInfo('couponInfo', coupon, '원 할인');
  showButtons(basePrice > 0 || additionalPrice > 0);
}

export function calculateEstimate(): void {
  const components = readBaseRows();
  if (!components.length) {
    clearCurrent();
    return;
  }
  const math = mathOf(components);
  if (!math) return;
  if (math.baseEstimateDetail) showCurrent(math, components);
  else showBaseSection(false);
}

/** 제품을 고른 줄이 있는데 제품 목록이 아직 없다. 이때 셈하면 제품 값이 빠져 추가금만 남는다. */
export function isWaitingForProducts(): boolean {
  return !getProducts().length && readBaseRows().some((component) => !!component.productId);
}

export function collectCurrentEstimate(): EstimateItem | null {
  if (isWaitingForProducts()) return null;
  const components = readBaseRows();
  const math = components.length ? mathOf(components) : null;
  if (!math?.normalizedComponents.length) return null;
  const { normalizedComponents, displayParts, options, additionalPrice } = math;
  const count = normalizedComponents.length;
  const single = displayParts[0] || '기본 구성';
  return {
    productId: null,
    productName: count >= 2 ? '복합 기본' : single,
    displayName: count >= 2 ? `복합 기본 (${count}건)` : single,
    widthMm: 0,
    basePrice: math.basePriceCollect,
    options,
    additionalPrice,
    totalPrice: math.totalPriceCollect,
    baseComponents: normalizedComponents,
    notes: collectNotes(),
  };
}
