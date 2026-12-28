/** 접어 둔 구성품 줄에 보여 줄 이름 · 규격 · 단가. */
import { html, NOTHING, type Html } from '../../shell/html';
import { formatNumber, numberOrZero } from '../base/numbers';
import type { BaseComponent, UnitPrices } from '../base/types';
import { formatBaseWidthDisplay } from '../base/width-text';
import { findProduct } from '../money/find-product';
import { computeEstimateMath } from '../money/estimate-math';
import { getProducts } from '../state';

export interface RowSummary {
  name: string;
  spec: string;
  unitPrice: Html;
}

const won = (value: unknown): string => formatNumber(numberOrZero(value));

function unitPriceOf({ pricing_type: type, price_1m: per1m, price_30cm: per30, price_1cm: per1 }: UnitPrices): { text: string; chip: Html } {
  if (type === '1m') {
    return { text: `1m ${won(per1m)}`, chip: numberOrZero(per1m) ? html`1m <b>${won(per1m)}원</b>` : NOTHING };
  }
  const chip = numberOrZero(per30) ? html`30cm <b>${won(per30)}원</b> · 1cm <b>${won(per1)}원</b>` : NOTHING;
  return { text: `30cm ${won(per30)}`, chip };
}

function summarize(mode: string, name: string, row: BaseComponent, prices?: UnitPrices): RowSummary {
  const unit = prices ? unitPriceOf(prices) : { text: '', chip: NOTHING };
  return { name, spec: [mode, formatBaseWidthDisplay(row), unit.text].filter(Boolean).join(' · '), unitPrice: unit.chip };
}

export function describeRow(row: BaseComponent): RowSummary {
  if (row.mode === 'manual') {
    const prices = row.manualPricing ?? {};
    return summarize('커스텀', row.manualName || (prices.pricing_type === '1m' ? '커스텀 (1m)' : '커스텀 (30cm)'), row, prices);
  }
  if (row.mode === 'direct') {
    const names = (row.additionalFees ?? []).map(({ name }) => name).filter(Boolean);
    return summarize('직접', names.join(' · ') || '직접', row);
  }
  const product = findProduct(getProducts(), row.productId);
  return product ? summarize('제품선택', product.name || '제품', row, product) : summarize('제품선택', '제품 미선택', row);
}

export function rowPrice(row: BaseComponent): number {
  try {
    return numberOrZero(computeEstimateMath([row], getProducts(), []).basePriceCalculate);
  } catch {
    // 가로를 적는 중이면 아직 셈할 수 없다. 잘못 적었다는 알림은 견적을 셈하는 쪽에서 띄운다.
    return 0;
  }
}

export function isEmptyRow(row: BaseComponent): boolean {
  return row.mode !== 'manual' && !row.productId && !row.additionalFees?.length && !(Number(row.widthMm) > 0);
}
