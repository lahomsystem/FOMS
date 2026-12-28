/** 견적 한 개의 금액. 서버의 `foms/areas/estimate/service/pricing.py` 와 같은 값을 내야 한다. */

import { formatNumber, numberOrZero } from '../base/numbers';
import type { AdditionalFee, BaseComponent, OptionRow, PricedOption, Product, UnitPrices } from '../base/types';
import { formatBaseWidthDisplay } from '../base/width-text';
import { findProduct } from './find-product';

type Products = readonly (Product | null)[] | null | undefined;

/** `…Calculate` 는 화면에 보이는 셈이고, `…Collect` 는 견적에 담기는 구성품만 더한 값이다. */
export interface EstimateMath {
  basePriceCalculate: number;
  basePriceCollect: number;
  baseEstimateDetail: string;
  normalizedComponents: BaseComponent[];
  displayParts: string[];
  options: PricedOption[];
  additionalPrice: number;
  additionalOptionsDetail: string;
  totalPriceCalculate: number;
  totalPriceCollect: number;
}

/** 단가를 찾은 구성품. `note` 는 셈 내역에만 붙는다. */
interface Priced {
  price: number;
  kept: BaseComponent;
  label: string;
  note: string;
}

/** 구성품 하나의 셈. `kept` 가 없으면 견적에 담지 않는다. */
interface ComponentMath {
  price: number;
  kept: BaseComponent | null;
  detail: string[];
  parts: string[];
}

/** 슬라이딩과 붙박이장은 이보다 짧게 적어도 이 가로의 값을 받는다. */
function minPriceWidthMm(product: Product): number {
  const category = String(product.category || '');
  if (category.includes('슬라이딩')) return 2400;
  if (category.includes('붙박이')) return 1500;
  return 0;
}

/** 30cm 를 채우고 남은 길이는 1cm 단위로 올려 받는다. */
function thirtyPrice(widthMm: number, price30: number, price1: number): number {
  return Math.floor(widthMm / 300) * price30 + Math.ceil((widthMm % 300) / 10) * price1;
}

/** 직원이 적은 가로 글은 있을 때만 담는다. */
function withWidthText(kept: BaseComponent, component: BaseComponent): BaseComponent {
  const widthInput = String(component.widthInput || '').trim();
  return widthInput ? { ...kept, widthInput } : kept;
}

function manualUnit(widthMm: number, prices: UnitPrices | null | undefined): { price: number; manualPricing: UnitPrices } | null {
  if (prices?.pricing_type === '1m') {
    const meter = numberOrZero(prices.price_1m);
    if (meter <= 0) return null;
    return { price: (widthMm / 1000) * meter, manualPricing: { pricing_type: '1m', price_1m: meter } };
  }
  const price30 = numberOrZero(prices?.price_30cm);
  const price1 = numberOrZero(prices?.price_1cm);
  if (price30 <= 0 || price1 <= 0) return null;
  return {
    price: thirtyPrice(widthMm, price30, price1),
    manualPricing: { pricing_type: '30cm', price_30cm: price30, price_1cm: price1 },
  };
}

function priceManual(component: BaseComponent, widthMm: number): Priced | null {
  const unit = manualUnit(widthMm, component.manualPricing);
  if (!unit) return null;
  const { price, manualPricing } = unit;
  const manualName = component.manualName || '';
  const kept = { mode: 'manual', widthMm, additionalFees: component.additionalFees || [], manualPricing, manualName };
  const label = String(manualName).trim() || `직접입력(${manualPricing.pricing_type})`;
  return { price, kept: withWidthText(kept, component), label, note: '' };
}

/** 모르는 가격 방식이면 0원이다. */
function catalogPrice(product: Product, widthMm: number): number {
  if (product.pricing_type === '1m') return (widthMm / 1000) * Number(product.price_1m || 0);
  if (product.pricing_type !== '30cm') return 0;
  return thirtyPrice(widthMm, Number(product.price_30cm || 0), Number(product.price_1cm || 0));
}

function priceSelected(component: BaseComponent, widthMm: number, products: Products): Priced | null {
  const productId = numberOrZero(component.productId);
  const product = productId ? findProduct(products, productId) : null;
  if (!product) return null;
  const priceWidth = Math.max(widthMm, minPriceWidthMm(product));
  const kept = { mode: 'select', productId, widthMm, additionalFees: component.additionalFees || [] };
  return {
    price: catalogPrice(product, priceWidth),
    kept: withWidthText(kept, component),
    label: product.name,
    note: priceWidth > widthMm ? ` (최소 ${formatNumber(priceWidth)}mm 값)` : '',
  };
}

/** 단가를 찾지 못해도 추가금이 있으면 견적에 담는다. */
function keepForFees(component: BaseComponent, widthMm: number): BaseComponent {
  const common = { mode: component.mode || 'select', widthMm, additionalFees: component.additionalFees || [] };
  const kept = withWidthText(common, component);
  if (component.mode === 'manual' && component.manualPricing) {
    return { ...kept, manualPricing: component.manualPricing, manualName: component.manualName || '' };
  }
  return { ...kept, productId: component.productId || null };
}

function feeText(fee: AdditionalFee): string {
  return `${fee.name || '추가금'} ${formatNumber(numberOrZero(fee.amount))}원`;
}

function priceComponent(component: BaseComponent, products: Products): ComponentMath {
  const widthMm = numberOrZero(component.widthMm);
  const fees = Array.from(component.additionalFees || []);
  const byUnit = component.mode === 'manual' ? priceManual : priceSelected;
  const unit = widthMm > 0 ? byUnit(component, widthMm, products) : null;
  // 0원 아래 추가금은 견적에 담을지 정할 때만 헤아리고 금액에서는 빼지 않는다.
  const feeTotal = fees.reduce((sum, fee) => sum + numberOrZero(fee.amount), 0);
  const kept = unit?.kept ?? (feeTotal > 0 ? keepForFees(component, widthMm) : null);

  const paidFees = fees.filter((fee) => numberOrZero(fee.amount) > 0);
  const feeTexts = paidFees.map(feeText);
  const addedTexts = feeTexts.map((text) => `+ ${text}`);
  const title = unit ? `${unit.label} ${formatBaseWidthDisplay(unit.kept)}` : '';
  const feeParts = widthMm > 0 ? addedTexts : kept ? feeTexts : [];
  return {
    price: paidFees.reduce((sum, fee) => sum + numberOrZero(fee.amount), unit?.price ?? 0),
    kept,
    detail: [...(unit ? [title + unit.note] : []), ...addedTexts],
    parts: [...(unit ? [title] : []), ...feeParts],
  };
}

function priceOptions(rows: readonly (OptionRow | null)[]): PricedOption[] {
  const options: PricedOption[] = [];
  for (const row of rows) {
    if (!row?.name) continue;
    const price = numberOrZero(row.price);
    // 0원 옵션은 기본 구성이라 견적에 남긴다.
    if (price >= 0) options.push({ name: row.name, price, quantity: numberOrZero(row.quantity) || 1 });
  }
  return options;
}

/** 이름이 같은 옵션은 한 줄로 합쳐 보여 준다. */
function optionsDetail(options: readonly PricedOption[]): string {
  const byName = new Map<string, { quantity: number; amount: number }>();
  for (const { name, price, quantity } of options) {
    const amount = price * quantity;
    const before = byName.get(name);
    byName.set(name, before ? { quantity: before.quantity + quantity, amount: before.amount + amount } : { quantity, amount });
  }
  return Array.from(byName, ([name, sum]) => `${name} × ${sum.quantity} (${formatNumber(sum.amount)}원)`).join(', ');
}

/** 가로를 적었는데 숫자로 읽지 못하면 셈을 멈춘다. `0` 이라고 적은 것은 넘어간다. */
function checkWidths(components: readonly BaseComponent[]): void {
  for (const component of components || []) {
    const raw = String(component?.widthInput || '').trim();
    if (!raw || numberOrZero(component?.widthMm) > 0) continue;
    if (/^0+(\.0+)?$/.test(raw.replace(/\s/g, ''))) continue;
    throw new Error(`가로(mm) 형식을 확인하세요: ${raw}`);
  }
}

/** 구성품과 옵션 줄의 금액, 내역 글, 저장할 모양을 한 번에 낸다. */
export function computeEstimateMath(
  components: readonly BaseComponent[],
  products: Products,
  optionRows: readonly (OptionRow | null)[] | null | undefined,
): EstimateMath {
  checkWidths(components);
  const priced = components.map((component) => priceComponent(component, products));
  const kept = priced.filter((one) => one.kept);
  const options = priceOptions(optionRows || []);
  const basePriceCalculate = priced.reduce((sum, one) => sum + one.price, 0);
  const basePriceCollect = kept.reduce((sum, one) => sum + one.price, 0);
  const additionalPrice = options.reduce((sum, { price, quantity }) => sum + price * quantity, 0);
  return {
    basePriceCalculate,
    basePriceCollect,
    baseEstimateDetail: priced.flatMap((one) => one.detail).join(' / '),
    normalizedComponents: kept.flatMap((one) => one.kept ?? []),
    displayParts: priced.flatMap((one) => one.parts),
    options,
    additionalPrice,
    additionalOptionsDetail: optionsDetail(options),
    totalPriceCalculate: basePriceCalculate + additionalPrice,
    totalPriceCollect: basePriceCollect + additionalPrice,
  };
}
