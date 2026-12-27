/** 구성품 줄에서 누르고 적는 일. 줄은 자주 새로 그려지므로 줄을 담는 상자에서 듣는다. */

import { appendHtml } from '../base/append';
import { updateBaseWidthPreview } from '../base/width-text';
import { calculateEstimate } from '../money/show-current';
import { baseRows, fillPrice1, readFee } from './base-row-read';
import { markMode, renderFee, showModeFields, showPricingFields } from './base-row-view';

function addFee(row: Element): void {
  const fees = row.querySelector('.base-additional-fees-list');
  if (fees) appendHtml(fees, renderFee({}));
}

function removeEmptyFees(row: Element): void {
  row.querySelectorAll('.base-additional-fee-item').forEach((item) => {
    const { name, amount } = readFee(item);
    if (!name && amount <= 0) item.remove();
  });
}

function changeMode(row: HTMLElement, mode: string): void {
  row.dataset.mode = mode;
  showModeFields(row);
  markMode(row);
  // '직접'은 추가금만 적는 방식이라 적을 줄이 하나는 있어야 한다. 다른 방식으로 바꾸면 빈 줄은 치운다.
  if (mode !== 'direct') removeEmptyFees(row);
  else if (!row.querySelector('.base-additional-fee-item')) addFee(row);
  calculateEstimate();
}

function removeRow(row: Element): void {
  if (baseRows().length <= 1) return;
  row.remove();
  calculateEstimate();
}

function onClick(event: Event): void {
  const target = event.target as Element;
  const row = target.closest<HTMLElement>('.base-component-row');
  if (!row) return;
  const modeButton = target.closest<HTMLElement>('.base-mode-btn');
  if (target.closest('.base-add-fee-btn')) {
    addFee(row);
    calculateEstimate();
  } else if (target.closest('.base-remove-fee-btn')) {
    target.closest('.base-additional-fee-item')?.remove();
    calculateEstimate();
  } else if (modeButton) {
    changeMode(row, modeButton.dataset.mode ?? '');
  } else if (target.closest('.base-remove-btn')) {
    removeRow(row);
  }
}

function onInput(event: Event): void {
  const target = event.target as Element;
  const row = target.closest('.base-component-row');
  if (!row) return;
  if (target.classList.contains('base-manual-price30')) fillPrice1(row);
  if (target.classList.contains('base-width-input')) updateBaseWidthPreview(row);
  calculateEstimate();
}

function onChange(event: Event): void {
  const target = event.target as HTMLSelectElement;
  const row = target.closest<HTMLElement>('.base-component-row');
  if (!row) return;
  if (target.classList.contains('base-mode-select')) {
    changeMode(row, target.value || 'select');
    return;
  }
  if (target.classList.contains('base-manual-pricing-type')) {
    showPricingFields(row);
    if (target.value !== '1m') fillPrice1(row);
  }
  calculateEstimate();
}

export function listenToBaseRows(container: Element): void {
  container.addEventListener('click', onClick);
  container.addEventListener('input', onInput);
  container.addEventListener('change', onChange);
}
