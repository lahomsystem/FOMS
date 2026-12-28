/** 저장된 견적 목록의 한 줄. */
import { html, NOTHING, type Html } from '../../shell/html';
import { formatNumber } from '../base/numbers';
import type { SavedEstimate } from '../base/types';
import { isUnitPriceMetaVisible } from '../money/unit-price-view';

/** 목록에서 보이는 값. 쿠폰을 빼고, 배송비는 금액에 넣기로 한 견적만 더한다. */
function finalPrice({ estimate_data: data }: SavedEstimate): number {
  if (!data) return 0;
  const discounted = Math.max(0, (data.totalPrice || 0) - (data.coupon_discount || 0));
  return data.shipping_included ? discounted + (data.shipping_cost || 0) : discounted;
}

function productText({ estimate_data: data }: SavedEstimate): string {
  const estimates = Array.isArray(data?.estimates) ? data.estimates : [];
  const [first] = estimates;
  if (!first) return '제품 정보 없음';
  // 아주 오래된 견적은 제품을 통째로 담아 두었다.
  const name = first.displayName || first.productName || (first.product ? first.product.name : '알 수 없음');
  return estimates.length > 1 ? `${name} 외 ${estimates.length - 1}건` : String(name);
}

function iconButton(look: string, title: string, icon: string, data: Html): Html {
  return html`<button type="button" class="btn btn-xs ${look}" title="${title}" ${data}><i class="fas ${icon}"></i></button>`;
}

export function rowHtml(saved: SavedEstimate): Html {
  const { id, customer_name: customer = '', created_at: createdAt } = saved;
  const unitPrice = isUnitPriceMetaVisible() ? html`<div class="saved-estimate-unit-meta small text-muted mt-1"></div>` : NOTHING;
  return html`
    <div class="list-group-item list-group-item-action p-3 border-bottom saved-estimate-row" data-estimate-id="${id}">
      <div class="d-flex justify-content-between align-items-start mb-1">
        <h6 class="mb-0 fw-bold text-truncate saved-estimate-customer-name">${customer}</h6>
        <small class="text-muted">${createdAt ? new Date(createdAt).toLocaleDateString() : ''}</small>
      </div>
      <p class="mb-1 small text-dark">${productText(saved)}</p>
      ${unitPrice}
      <div class="d-flex justify-content-between align-items-center mt-2">
        <span class="fw-bold text-primary">${formatNumber(finalPrice(saved))}원</span>
        <div class="d-flex gap-1">
          ${iconButton('btn-outline-primary load-estimate-btn', '불러오기', 'fa-folder-open', html`data-id="${id}"`)}
          ${iconButton('btn-outline-success match-order-btn', '주문 매칭', 'fa-link', html`data-estimate-id="${id}" data-customer-name="${customer}"`)}
          ${iconButton('btn-outline-danger delete-estimate-btn', '삭제', 'fa-trash-alt', html`data-id="${id}"`)}
        </div>
      </div>
    </div>`;
}
