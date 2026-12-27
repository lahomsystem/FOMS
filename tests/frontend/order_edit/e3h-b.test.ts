/** 폰 주문서: 품목 금액이 생기면 숨겨 둔 금액 줄 넷을 모두 켠다. */

import { afterEach, expect, it } from 'vitest';
import { erpRecalcItemsTotal } from '../../../frontend/order_edit/shared/amount-fields';

const ROWS = ['erp-free-input-section', 'erp-discount-section', 'erp-remaining-section', 'erp-cash-receipt-section'];
const HIDDEN = 'order-tab-start-hidden';

afterEach(() => { document.body.innerHTML = ''; });

it('금액이 있을 때만 네 줄이 보인다', () => {
  const seen = (): string[] => ROWS.filter((id) => {
    const row = document.getElementById(id)!;
    return !row.classList.contains(HIDDEN) && row.style.display !== 'none';
  });
  document.body.innerHTML = `<div id="erp-items"></div><b id="erp-items-total"></b>${ROWS.map((id) => `<div id="${id}" class="${HIDDEN}"></div>`).join('')}`;
  erpRecalcItemsTotal();
  expect(seen()).toEqual([]);
  document.getElementById('erp-items')!.innerHTML = '<input data-erp="price" value="1,000">';
  erpRecalcItemsTotal();
  expect(seen()).toEqual(ROWS);
});
