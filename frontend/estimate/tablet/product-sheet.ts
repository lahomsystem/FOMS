/** 제품 고르기 창. 목록에서 고르거나, 제품 이름을 적는 줄 · 금액만 적는 줄로 바꾼다. */
import { formatNumber, numberOrZero } from '../base/numbers';
import { getProducts } from '../state';
import { rebuildBaseGrid, setBaseMode } from './base-rows';
import { button, make, pressIn, tell } from './parts';
import { type Choice, choiceButtons, choicesOf, closePicker, showPicker } from './picker';

/** 제품 이름 옆에 단가를 함께 보인다. */
function productChoices(select: HTMLSelectElement): Choice[] {
  const products = new Map(getProducts().filter((product) => product?.id != null).map((product) => [String(product.id), product]));
  return choicesOf(select).map((choice) => {
    const product = products.get(choice.value);
    if (!product) return choice;
    const perMeter = product.pricing_type === '1m';
    const price = formatNumber(numberOrZero(perMeter ? product.price_1m : product.price_30cm));
    return { ...choice, meta: `${price} / ${perMeter ? '1m' : '30cm'}` };
  });
}

/** 원래 줄에 추가금 한 줄을 더하고 채운다. */
function addFee(row: HTMLElement, name: string, amount: string): void {
  pressIn(row, '.base-add-fee-btn');
  window.setTimeout(() => {
    const last = Array.from(row.querySelectorAll('.base-additional-fee-item')).pop();
    if (last) {
      tell(last.querySelector<HTMLInputElement>('.base-additional-fee-name'), name, 'input');
      tell(last.querySelector<HTMLInputElement>('.base-additional-fee-amount'), amount, 'input');
    }
    rebuildBaseGrid();
  }, 0);
}

function field(placeholder: string): HTMLInputElement {
  const input = make('input', 'wdc2-psheet__in');
  input.type = 'text';
  input.placeholder = placeholder;
  return input;
}

function directPart(row: HTMLElement, index: number): HTMLElement {
  const name = field('항목명');
  const amount = field('금액');
  amount.setAttribute('inputmode', 'numeric');
  const add = button('wdc2-psheet__addbtn', '추가', () => {
    const written = name.value.trim();
    const price = amount.value.replace(/[^\d.-]/g, '');
    if (!written && !price) return;
    closePicker();
    // 추가금을 먼저 더한다. 줄을 먼저 바꾸면 빈 추가금이 하나 더 생긴다.
    addFee(row, written, price);
    setBaseMode(row, 'direct', index);
  });
  const direct = make('div', 'wdc2-psheet__direct');
  direct.hidden = true;
  direct.append(name, amount, add);
  return direct;
}

export function openProductSheet(row: HTMLElement, index: number): void {
  const select = row.querySelector<HTMLSelectElement>('.base-product-select');
  if (!select) return;
  const catalog = make('div', 'wdc2-psheet__grid');
  catalog.append(...choiceButtons(productChoices(select), select.value, (value) => tell(select, value, 'change')));
  const direct = directPart(row, index);
  const show = (choosing: boolean) => {
    catalogTab.classList.toggle('is-active', choosing);
    directTab.classList.toggle('is-active', !choosing);
    catalog.hidden = !choosing;
    direct.hidden = choosing;
  };
  const catalogTab = button('wdc2-psheet__tab is-active', '선택', () => show(true));
  const customTab = button('wdc2-psheet__tab', 'CUSTOM', () => {
    closePicker();
    setBaseMode(row, 'manual', index);
  });
  const directTab = button('wdc2-psheet__tab', '직접입력', () => show(false));
  const tabs = make('div', 'wdc2-psheet__tabs');
  tabs.append(catalogTab, customTab, directTab);
  showPicker('제품 선택', [tabs, catalog, direct], 'product');
}
