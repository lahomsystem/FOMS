/** 입력 칸의 추가 옵션 목록. */
import { parsePrice } from '../base/numbers';
import type { OptionRow } from '../base/types';
import { openOptionPicker } from '../picker/multi-add';
import { appendOptionRow, optionFields, type OptionRowSetup } from './option-row';
import { isShown } from './swap';

export { appendOptionRow } from './option-row';

/** 저장된 옵션을 줄로 되살린다. 이름 없는 것은 넘긴다. */
export function loadOptionRows(
  container: Element | null,
  options: readonly OptionRow[] | null | undefined,
  { formatPriceOnInput }: Pick<OptionRowSetup, 'formatPriceOnInput'> = {},
): void {
  if (!Array.isArray(options)) return;
  options.forEach((option: OptionRow | null, index) => {
    if (option?.name) appendOptionRow(container, { optionId: `opt_${Date.now()}_${index}`, option, formatPriceOnInput });
  });
}

function writtenName(row: HTMLElement): string {
  const { select, name } = optionFields(row);
  if (isShown(select) && select.value) return select.value.split('|').slice(0, 2).join(' > ');
  return isShown(name) ? name.value : '';
}

/** 화면에 적힌 옵션. 0원 옵션도 싣고, 이름이나 금액이 빈 줄만 뺀다. */
export function readOptionRows(): OptionRow[] {
  return Array.from(document.querySelectorAll<HTMLElement>('.additional-option-item')).flatMap((row) => {
    const { price, quantity } = optionFields(row);
    const name = writtenName(row);
    if (!name || !price.value.trim()) return [];
    return [{ name, price: parsePrice(price.value), quantity: parseInt(quantity.value, 10) || 1 }];
  });
}

export function startAddOptionButton(): void {
  document.getElementById('addOptionBtn')?.addEventListener('click', () => {
    if (openOptionPicker()) return;
    appendOptionRow(document.getElementById('additionalOptionsContainer'), { forceMode: 'select' });
  });
}
