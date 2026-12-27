/** 구성품 줄 그리기. 숨길 칸은 HTML 에 적지 않고 그린 뒤에 숨긴다. */

import { html, type Html } from '../../shell/html';
import { computeAutoPrice1cmFrom30cm, formatPrice } from '../base/numbers';
import type { AdditionalFee, Amount, BaseComponent, Product, UnitPrices } from '../base/types';
import { getProducts } from '../state';

/** 추가금을 여러 줄로 나누기 전의 견적은 금액 하나만 `additionalFee` 에 담았다. */
export type StoredComponent = BaseComponent & { additionalFee?: Amount };

const MODES = [
  { mode: 'select', label: '제품선택', color: 'info' },
  { mode: 'manual', label: '커스텀', color: 'warning' },
  { mode: 'direct', label: '직접', color: 'secondary' },
];

function byName(a: Product, b: Product): number {
  return String(a.name || '').localeCompare(String(b.name || ''), 'ko');
}

function productOption({ id, name }: Product): Html {
  return html`<option value="${id}">${name || ''}</option>`;
}

/** 제품 고르기 칸의 항목. 분류 없는 제품이 먼저 나오고, 나머지는 분류로 묶어 가나다 차례로 놓는다. */
export function productOptions(): Html {
  const groups = new Map<string, Product[]>();
  for (const product of getProducts()) {
    if (!product) continue;
    const category = String(product.category ?? '').trim();
    groups.set(category, [...(groups.get(category) ?? []), product]);
  }
  const loose = groups.get('') ?? [];
  groups.delete('');
  const grouped = Array.from(groups).sort(([a], [b]) => a.localeCompare(b, 'ko'));
  return html`<option value="">제품을 선택하세요</option>${loose.sort(byName).map(productOption)}${grouped.map(
    ([category, products]) => html`<optgroup label="${category}">${products.sort(byName).map(productOption)}</optgroup>`,
  )}`;
}

function selectedIf(chosen: boolean): string {
  return chosen ? 'selected' : '';
}

function modeColumn(current: string): Html {
  return html`
    <div class="col-6 col-md-3 base-mode-col">
      <label class="form-label small mb-1">방식</label>
      <select class="form-select form-select-sm base-mode-select" aria-label="방식">
        ${MODES.map(({ mode, label }) => html`<option value="${mode}" ${selectedIf(mode === current)}>${label}</option>`)}
      </select>
      <div class="d-none base-mode-btn-hooks" aria-hidden="true">
        ${MODES.map(({ mode, label, color }) => html`
          <button type="button" class="btn btn-sm btn-${mode === current ? '' : 'outline-'}${color} base-mode-btn" data-mode="${mode}">${label}</button>`)}
      </div>
    </div>`;
}

function manualPrices(pricing: UnitPrices): Html {
  const type = pricing.pricing_type || '30cm';
  const price30 = pricing.price_30cm ?? '';
  const price1 = pricing.price_1cm ?? (price30 ? computeAutoPrice1cmFrom30cm(price30) : 0);
  return html`
    <div class="row g-2 align-items-end">
      <div class="col-4">
        <label class="form-label small mb-1">단가 방식</label>
        <select class="form-select form-select-sm base-manual-pricing-type">
          <option value="30cm" ${selectedIf(type === '30cm')}>30cm/1cm</option>
          <option value="1m" ${selectedIf(type === '1m')}>1m</option>
        </select>
      </div>
      <div class="col-5 base-manual-30cm-col">
        <label class="form-label small mb-1">30cm(원)</label>
        <input type="text" inputmode="numeric" class="form-control form-control-sm base-manual-price30" placeholder="예: 187,000" value="${formatPrice(String(price30))}">
      </div>
      <div class="col-3 base-manual-1cm-col">
        <label class="form-label small mb-1">1cm(자동)</label>
        <input type="text" inputmode="numeric" class="form-control form-control-sm base-manual-price1" readonly value="${formatPrice(String(price1)) || '0'}">
      </div>
      <div class="col-8 base-manual-1m-col">
        <label class="form-label small mb-1">1m(원)</label>
        <input type="text" inputmode="numeric" class="form-control form-control-sm base-manual-price1m" placeholder="예: 330,000" value="${formatPrice(String(pricing.price_1m ?? ''))}">
      </div>
    </div>`;
}

function detailsColumn({ manualName, manualPricing }: StoredComponent): Html {
  return html`
    <div class="col-12 col-md-5 base-details-area">
      <div class="base-select-area">
        <label class="form-label small mb-1">제품</label>
        <select class="form-select form-select-sm base-product-select">${productOptions()}</select>
      </div>
      <div class="base-manual-area">
        <div class="mb-2">
          <label class="form-label small mb-1">제품명</label>
          <input type="text" class="form-control form-control-sm base-manual-name" placeholder="제품명 입력" value="${manualName}">
        </div>
        ${manualPrices(manualPricing || {})}
      </div>
    </div>`;
}

/** 견적을 다시 열면 숫자보다 직원이 적은 가로 글을 먼저 보여 준다. */
function widthText({ widthInput, widthMm }: StoredComponent): string {
  return String(widthInput ?? '').trim() ? String(widthInput) : String(widthMm ?? '');
}

function widthColumn(component: StoredComponent): Html {
  return html`
    <div class="col-6 col-md-3 base-width-col">
      <label class="form-label small mb-1">가로(mm)</label>
      <input type="text" class="form-control form-control-sm base-width-input" inputmode="numeric" placeholder="예: 4470 또는 4120+4121+2354" value="${widthText(component)}">
      <div class="form-text small base-width-preview text-muted py-0" aria-live="polite"></div>
    </div>`;
}

export function renderFee({ name, amount }: AdditionalFee): Html {
  return html`
    <div class="row g-2 align-items-end mb-2 base-additional-fee-item">
      <div class="col-12 col-md-5">
        <input type="text" class="form-control form-control-sm base-additional-fee-name" placeholder="제품명 입력" value="${name || ''}">
      </div>
      <div class="col-12 col-md-4">
        <input type="text" inputmode="numeric" class="form-control form-control-sm base-additional-fee-amount" placeholder="금액 (원)" value="${formatPrice(String(amount || ''))}">
      </div>
      <div class="col-12 col-md-3 text-end">
        <button type="button" class="btn btn-sm btn-outline-danger base-remove-fee-btn" title="삭제"><i class="fas fa-times"></i></button>
      </div>
    </div>`;
}

function storedFees({ additionalFees, additionalFee }: StoredComponent): AdditionalFee[] {
  return additionalFees || (additionalFee ? [{ name: '', amount: additionalFee }] : []);
}

export function renderBaseRow(component: StoredComponent): Html {
  const mode = component.mode || 'select';
  return html`
    <div class="card mb-2 border-light base-component-row" data-mode="${mode}">
      <div class="card-body py-2">
        <div class="row g-2 align-items-end">
          ${modeColumn(mode)}${detailsColumn(component)}${widthColumn(component)}
          <div class="col-6 col-md-1 text-end">
            <button type="button" class="btn btn-sm btn-outline-danger base-remove-btn" title="삭제"><i class="fas fa-times"></i></button>
          </div>
        </div>
        <div class="mt-2">
          <label class="form-label small mb-2">추가 항목</label>
          <div class="base-additional-fees-list">${storedFees(component).map(renderFee)}</div>
          <div class="mt-2">
            <button type="button" class="btn btn-sm btn-outline-primary base-add-fee-btn"><i class="fas fa-plus"></i> 직접입력</button>
          </div>
        </div>
      </div>
    </div>`;
}

function showIf(row: Element, selector: string, shown: boolean): void {
  const part = row.querySelector<HTMLElement>(selector);
  if (part) part.style.display = shown ? '' : 'none';
}

/** 고른 단가 방식의 칸만 보인다. */
export function showPricingFields(row: Element): void {
  const perMeter = row.querySelector<HTMLSelectElement>('.base-manual-pricing-type')?.value === '1m';
  showIf(row, '.base-manual-30cm-col', !perMeter);
  showIf(row, '.base-manual-1cm-col', !perMeter);
  showIf(row, '.base-manual-1m-col', perMeter);
}

/** 줄의 방식에 맞는 칸만 보인다. '직접'에서는 가로를 숨기기만 하고 적은 값은 남긴다. */
export function showModeFields(row: HTMLElement): void {
  const { mode } = row.dataset;
  showIf(row, '.base-select-area', mode === 'select');
  showIf(row, '.base-manual-area', mode === 'manual');
  showIf(row, '.base-width-col', mode !== 'direct');
}

/** 방식 고르기 칸과 단추를 줄의 방식에 맞춘다. */
export function markMode(row: HTMLElement): void {
  const current = row.dataset.mode ?? '';
  const select = row.querySelector<HTMLSelectElement>('.base-mode-select');
  if (select) select.value = current;
  for (const { mode, color } of MODES) {
    const button = row.querySelector(`.base-mode-btn[data-mode="${mode}"]`);
    button?.classList.remove(`btn-${color}`, `btn-outline-${color}`);
    button?.classList.add(mode === current ? `btn-${color}` : `btn-outline-${color}`);
  }
}
