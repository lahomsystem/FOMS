/** 태블릿 화면의 숫자. 원래 결과 칸에 적힌 것을 옮겨 적는다. */
import { formatNumber } from '../base/numbers';
import { baseRows } from '../form/base-row-read';
import { noteItems, optionItems } from './option-rows';
import { slot, textOf } from './parts';

const byId = (id: string): HTMLElement | null => document.getElementById(id);
const wonOf = (id: string): string => textOf(byId(id)) || '0원';

export function estimateCards(): HTMLElement[] {
  return Array.from(document.querySelectorAll<HTMLElement>('#estimatesListContainer .card[data-estimate-id]'));
}

/** `할인` 이나 `배송비` 칸에 적힌 숫자. */
function writtenNumber(id: string): number {
  return Number((byId(id) as HTMLInputElement).value.replace(/[^\d.-]/g, '')) || 0;
}

export function showCounts(): void {
  const base = baseRows().length;
  const options = optionItems().length;
  const notes = noteItems().length;
  slot('basecount').textContent = `${base ? `${base}행 · ` : ''}필수`;
  slot('optcount').textContent = options ? `${options}건` : '';
  slot('notecount').textContent = `${notes ? `${notes}건 · ` : ''}견적서 표기`;
  slot('curbasecnt').textContent = base ? `${base}행` : '';
  slot('curoptcnt').textContent = options ? `${options}건` : '';
}

export function showFinal(): void {
  slot('final').textContent = wonOf('finalPrice');
  slot('curtotal').textContent = wonOf('finalPrice');
}

export function showBreakdown(): void {
  slot('baseval').textContent = wonOf('totalBasePrice');
  slot('optval').textContent = `+${wonOf('totalAdditionalPrice')}`;
}

export function showStrip(): void {
  slot('discval').textContent = `−${formatNumber(writtenNumber('globalCouponValue'))}원`;
  slot('shipval').textContent = `+${formatNumber(writtenNumber('shippingCost'))}원`;
  slot('shipnote').textContent = (byId('shippingIncluded') as HTMLInputElement).checked ? '포함' : '별도';
}

export function showEstimateTotals(): void {
  const count = estimateCards().length;
  slot('listcount').textContent = count ? `${count}건` : '';
  slot('footcount').textContent = count ? `· ${count}건` : '';
  slot('alltotal').textContent = wonOf('totalAllFinalPrice');
  const save = byId('saveEstimateBtn');
  document.querySelector<HTMLButtonElement>('.wdc2-panel__save')!.disabled = !save || save.style.display === 'none';
  document.querySelector<HTMLButtonElement>('.wdc2-panel__new')!.disabled = !byId('resetEstimateBtn');
}
