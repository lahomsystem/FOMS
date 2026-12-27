/** 입력 칸의 구성품 줄. 줄마다 제품을 고르거나 단가를 직접 적고 추가금을 붙인다. */

import { appendHtml } from '../base/append';
import { html, NOTHING, setHtml } from '../../shell/html';
import { updateBaseWidthPreview } from '../base/width-text';
import { calculateEstimate } from '../money/show-current';
import { getProducts } from '../state';
import { listenToBaseRows } from './base-row-events';
import { baseRows } from './base-row-read';
import { productOptions, renderBaseRow, showModeFields, showPricingFields, type StoredComponent } from './base-row-view';

export { readBaseRows } from './base-row-read';
export { productOptions, renderBaseRow, type StoredComponent } from './base-row-view';

function rowsContainer(): HTMLElement | null {
  return document.getElementById('baseComponentsContainer');
}

/** 갓 그린 줄에서 방식에 맞지 않는 칸을 숨기고 가로 합을 보여 준다. */
function finishRow(row: HTMLElement): void {
  showModeFields(row);
  showPricingFields(row);
  updateBaseWidthPreview(row);
}

function chooseProduct(row: Element, { productId }: StoredComponent): void {
  const select = row.querySelector<HTMLSelectElement>('.base-product-select');
  if (!select || !productId) return;
  select.value = String(productId);
  // 제품 목록이 아직 안 왔으면 고를 제품이 없어 칸이 빈다. 적어 두었다가 목록이 오면 고른다.
  if (!getProducts().length) select.dataset.waitingProductId = String(productId);
}

/** 줄을 모두 새로 그린다. 구성품을 주지 않으면 빈 줄 하나를 둔다. */
export function ensureBaseRows(components?: readonly StoredComponent[] | null): void {
  const container = rowsContainer();
  if (!container) return;
  // 그리다 멈춰도 앞 견적의 줄이 남아 있으면 안 된다.
  setHtml(container, NOTHING);
  const list: readonly StoredComponent[] = Array.isArray(components) && components.length ? components : [{ mode: 'select' }];
  setHtml(container, html`${list.map(renderBaseRow)}`);
  baseRows().forEach((row, i) => {
    chooseProduct(row, list[i]!);
    finishRow(row);
  });
}

/** 제품 목록이 바뀌면 고르기 칸을 다시 채우고 고른 제품은 그대로 둔다. */
export function updateProductOptions(): void {
  const options = productOptions();
  for (const row of baseRows()) {
    const select = row.querySelector<HTMLSelectElement>('.base-product-select');
    if (!select) continue;
    const waiting = select.dataset.waitingProductId;
    const chosen = select.value || waiting;
    delete select.dataset.waitingProductId;
    setHtml(select, options);
    if (chosen) select.value = chosen;
    // 사람이 고른 것과 똑같이 알려야 칸 위에 그린 제품 이름이 바뀌고, 0원으로 셈한 값도 다시 셈한다.
    if (waiting) select.dispatchEvent(new Event('change', { bubbles: true }));
  }
}

function addRow(): void {
  const container = rowsContainer();
  if (!container) return;
  appendHtml(container, renderBaseRow({ mode: 'select' }));
  finishRow(container.lastElementChild as HTMLElement);
  calculateEstimate();
}

export function startBaseRows(): void {
  document.getElementById('addBaseComponentBtn')?.addEventListener('click', addRow);
  const container = rowsContainer();
  if (container) listenToBaseRows(container);
}
