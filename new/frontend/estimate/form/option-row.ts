/** 추가 옵션 한 줄. 단가표에서 고르거나 이름과 금액을 직접 적는다. */
import { html, type Html, NOTHING, setHtml } from '../../shell/html';
import { formatNumber, formatPrice } from '../base/numbers';
import type { OptionRow } from '../base/types';
import { formatAmountInput } from '../money/amount-input';
import { calculateEstimate } from '../money/show-current';
import { type ChoiceCategory, optionCategories } from '../state';
import { isShown, showSelect } from './swap';

export interface OptionRowSetup {
  optionId?: string | number;
  option?: OptionRow;
  /** 고르기 칸에서 고를 값. 주지 않으면 이름으로 찾는다. */
  matchedValue?: string | null;
  forceMode?: 'select' | 'input';
  /** 한글을 조합하는 중에도 금액 칸에 숫자만 남긴다. */
  formatPriceOnInput?: boolean;
}

interface Fields {
  row: HTMLElement;
  select: HTMLSelectElement;
  name: HTMLInputElement;
  price: HTMLInputElement;
  quantity: HTMLInputElement;
  toggle: HTMLElement;
}

export function optionFields(row: HTMLElement): Fields {
  return {
    row,
    select: row.querySelector('[data-category-option-select]')!,
    name: row.querySelector('[data-option-name]')!,
    price: row.querySelector('[data-option-price]')!,
    quantity: row.querySelector('[data-option-quantity]')!,
    toggle: row.querySelector('[data-toggle-direct-input]')!,
  };
}

function pricedOptions(category: ChoiceCategory): { name: string; price: number | string | null }[] {
  if (!Array.isArray(category?.options)) return [];
  return category.options.flatMap((option) =>
    option?.name && option.price !== undefined ? [{ name: option.name, price: option.price }] : []);
}

/** 고른 값 하나에 묶음 · 이름 · 금액을 함께 담는다. */
function optionValue(category: ChoiceCategory, name: string, price: number | string | null): string {
  return `${category.name}|${name}|${price}`;
}

function categoryGroup(category: ChoiceCategory): Html {
  const options = pricedOptions(category);
  if (!options.length) return NOTHING;
  return html`<optgroup label="${category.name}">${options.map(({ name, price }) =>
    html`<option value="${optionValue(category, name, price)}">${name} (${formatNumber(Number(price))}원)</option>`)}</optgroup>`;
}

function findMatchedValue(wanted: string | null | undefined): string {
  if (!wanted) return '';
  for (const category of optionCategories()) {
    const found = pricedOptions(category).find(({ name }) => name === wanted);
    if (found) return optionValue(category, found.name, found.price);
  }
  return '';
}

function priceText({ price }: OptionRow): string {
  return price == null ? '' : formatPrice(String(Math.max(0, parseFloat(String(price)) || 0)));
}

function rowContent(option: OptionRow): Html {
  return html`
    <div class="row gx-2 align-items-center">
      <div class="col-md-5">
        <label class="form-label small">카테고리 > 옵션 선택</label>
        <div class="d-flex gap-2 align-items-center">
          <button type="button" class="btn btn-sm btn-outline-secondary" data-toggle-direct-input title="직접입력"></button>
          <select class="form-select form-select-sm category-option-select flex-grow-1" data-category-option-select>
            <option value="">카테고리 > 옵션을 선택하세요</option>${optionCategories().map(categoryGroup)}
          </select>
          <input type="text" class="form-control form-control-sm option-name-input flex-grow-1" placeholder="또는 옵션명 직접 입력 (예: 화장대 > 화장대A)" data-option-name value="${option.name || ''}">
        </div>
      </div>
      <div class="col-md-3 price-col">
        <label class="form-label small">가격 (원)</label>
        <input type="text" class="form-control form-control-sm option-price-input" placeholder="가격을 입력하세요" data-option-price value="${priceText(option)}" inputmode="numeric">
      </div>
      <div class="col-md-2 quantity-col">
        <label class="form-label small">수량</label>
        <input type="number" class="form-control form-control-sm option-quantity-input" placeholder="수량" min="1" step="1" value="${Math.max(1, parseInt(String(option.quantity), 10) || 1)}" data-option-quantity>
      </div>
      <div class="col-md-2">
        <label class="form-label small invisible">작업</label>
        <button type="button" class="btn btn-sm btn-outline-danger remove-option-btn w-100 text-nowrap"><i class="fas fa-times"></i> 삭제</button>
      </div>
    </div>`;
}

function choose({ select, name, toggle }: Fields, choosing: boolean): void {
  showSelect(select, name, choosing);
  setHtml(toggle, choosing ? html`<i class="fas fa-keyboard"></i>` : html`<i class="fas fa-list"></i>`);
}

function takeChosen(fields: Fields): void {
  const { select, name, price, quantity } = fields;
  if (!select.value) {
    name.value = '';
    price.value = '';
    return;
  }
  const [category, option, amount] = select.value.split('|');
  name.value = `${category} > ${option}`;
  price.value = formatPrice(amount!);
  if (Number(quantity.value) < 1) quantity.value = '1';
  choose(fields, true);
  calculateEstimate();
}

function switchMode(fields: Fields): void {
  const { select, name, price } = fields;
  const choosing = !isShown(select);
  if (!choosing) select.value = '';
  name.value = '';
  price.value = '';
  choose(fields, choosing);
  calculateEstimate();
}

function listenToRow(fields: Fields, formatWhileTyping: boolean): void {
  const { row, select, name, price, quantity, toggle } = fields;
  select.addEventListener('change', () => takeChosen(fields));
  toggle.addEventListener('click', () => switchMode(fields));
  price.addEventListener('input', () => {
    if (formatWhileTyping) formatAmountInput(price);
    calculateEstimate();
  });
  name.addEventListener('input', calculateEstimate);
  quantity.addEventListener('input', calculateEstimate);
  row.querySelector('.remove-option-btn')!.addEventListener('click', () => {
    row.remove();
    calculateEstimate();
  });
}

export function appendOptionRow(container: Element | null, setup: OptionRowSetup = {}): void {
  if (!container) return;
  const row = document.createElement('div');
  row.className = 'additional-option-item';
  row.dataset.optionId = String(setup.optionId || Date.now());
  setHtml(row, rowContent(setup.option ?? {}));
  container.appendChild(row);
  const fields = optionFields(row);
  const matched = setup.matchedValue ?? findMatchedValue(setup.option?.name);
  fields.select.value = matched;
  choose(fields, setup.forceMode ? setup.forceMode === 'select' : Boolean(matched));
  listenToRow(fields, Boolean(setup.formatPriceOnInput));
}
