/** 저장소의 옛 계산기 스크립트를 그때그때 읽어 따로 떼어 돌리고, 옛 전역 이름을 내준다. */

import { readFileSync } from 'node:fs';
import { createContext, runInContext } from 'node:vm';
import type { BaseComponent, EstimateItem, OptionRow, Product, SavedEstimate } from '../../../../frontend/estimate/base/types';
import type { ResolvedWidth } from '../../../../frontend/estimate/base/width-text';
import type { EstimateMath } from '../../../../frontend/estimate/money/estimate-math';
import type { EstimateTotals } from '../../../../frontend/estimate/money/totals';
import type { UnitPriceSummary } from '../../../../frontend/estimate/money/unit-price';

const FILES = ['shared', 'spec-width-eval', 'pricing-core'];

type Text = (value: unknown) => string;
type Num = (value: unknown) => number;
type Products = readonly (Product | null)[] | null;
type NumberText = (value: number) => string;

interface OldUnitPrice {
  LS_KEY: string;
  isUnitPriceMetaVisible(): boolean;
  setUnitPriceMetaVisible(visible: boolean): void;
  deriveUnitPriceSummaryFromBaseComponents(components: unknown, products: Products, format?: NumberText): UnitPriceSummary;
  deriveEstimateUnitPriceSummary(estimate: EstimateItem | null, products: Products, format?: NumberText): UnitPriceSummary;
  deriveSavedEstimateUnitSummary(saved: SavedEstimate | null, products: Products, format?: NumberText): UnitPriceSummary;
  fillElementWithLines(element: Element | null, summary: UnitPriceSummary | null, options?: { fallbackText?: string }): void;
}

export interface OldNames {
  wdcComputeCurrentEstimateMath(
    components: readonly BaseComponent[], products: Products, options: readonly (OptionRow | null)[] | null, format?: NumberText,
  ): EstimateMath;
  wdcComputeAggregateTotals(estimates: unknown, coupon: unknown, shipping: unknown, included?: unknown): EstimateTotals;
  WdCalculatorUnitPriceMeta: OldUnitPrice;
  ceilToTens: Num;
  computeAutoPrice1cmFrom30cm: Num;
  parsePrice: Num;
  wdcParseAmount: Num;
  formatPrice: Text;
  formatNumber: NumberText;
  escapeHtml: Text;
  generateEstimateId(): string;
  isSameId(one: unknown, other: unknown): boolean;
  normalizeId(id: unknown): string | null;
  evalSpecWidthMm: Num;
  resolveBaseWidthFromInput(raw: unknown): ResolvedWidth;
  formatBaseWidthDisplay(component: unknown, format?: NumberText): string;
  updateBaseWidthPreview(row: Element | null): void;
}

/** 옛 스크립트가 문서 전체에 거는 듣기는 돈 셈과 상관없어, 글자를 만드는 일만 내준다. */
const documentForOld = {
  createElement: (tag: string) => document.createElement(tag),
  createTextNode: (text: string) => document.createTextNode(text),
};

/** `names` 로 시계나 저장소 같은 브라우저 이름을 바꿔 끼울 수 있다. */
export function loadOld(names: Record<string, unknown> = {}): OldNames {
  const own: Record<string, unknown> = { console, document: documentForOld, localStorage: window.localStorage, ...names };
  own.window = own;
  const context = createContext(own);
  for (const name of FILES) {
    const path = `static/js/wdcalculator/${name}.js`;
    runInContext(readFileSync(path, 'utf8').replace(/\r\n/g, '\n'), context, { filename: path });
  }
  return own as unknown as OldNames;
}
