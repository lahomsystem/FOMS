/** 왼쪽 제품 목록에 '체크 N'을 붙인다. 제품에 이어진 시트에 적은 줄 수다. */
import type { Wizard } from './board';
import { written } from './rows';

export function drawProductTags(wizard: Wizard): void {
  const { sheets } = wizard.state();
  for (const product of document.querySelectorAll<HTMLElement>('.dws-product[data-product-index]')) {
    const index = Number(product.dataset.productIndex);
    const count = sheets.filter((sheet) => sheet.product_index === index).reduce((sum, sheet) => sum + written(sheet).length, 0);
    product.querySelector('.ck-tag')?.remove();
    if (!count) continue;
    const tag = document.createElement('span');
    tag.className = 'ck-tag';
    tag.textContent = `체크 ${count}`;
    (product.querySelector('.dws-product-spec') ?? product.querySelector('.dws-product-body'))?.append(tag);
  }
}
