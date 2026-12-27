/** 매칭된 견적서 표 아래의 합계 줄을 그린다. */
import { escapeHtml } from '../shared/words';
import { formatNumber, type PaidAmount } from './matched-payment';

export interface EstimateMoney {
  totalBasePrice?: number;
  totalAdditionalPrice?: number;
  coupon_discount?: number;
  shipping_cost?: number;
  shipping_included?: boolean;
}

interface Row { row: string; name: string; nameLook?: string; sum: string; sumLook?: string }

function totalRow({ row, name, nameLook = '', sum, sumLook = '' }: Row): string {
  return `
                                        <tr class="${row}">
                                            <td colspan="3" class="text-end fw-bold${nameLook}">${name}</td>
                                            <td class="text-end fw-bold${sumLook}">${sum}원</td>
                                        </tr>
                `;
}

function partRows(base: number, extra: number): string {
  const look = { nameLook: ' order-match-part-name', sumLook: ' order-match-part-sum' };
  return totalRow({ row: 'order-match-base', name: '<i class="fas fa-cube me-1"></i>기본 견적 합계', sum: formatNumber(base), ...look })
    + totalRow({ row: 'order-match-extra', name: '<i class="fas fa-plus-circle me-1"></i>추가 옵션 합계', sum: formatNumber(extra), ...look });
}

function couponRow(coupon: number): string {
  if (coupon <= 0) return '';
  return totalRow({
    row: 'table-warning', name: '<i class="fas fa-tag me-1 text-warning"></i>할인 쿠폰', sum: `-${formatNumber(coupon)}`, sumLook: ' text-warning',
  });
}

function shippingRow(shipping: number): string {
  if (shipping <= 0) return '';
  return totalRow({
    row: 'table-secondary', name: '<i class="fas fa-truck me-1 text-secondary"></i>배송비', sum: formatNumber(shipping), sumLook: ' text-secondary',
  });
}

function finalRow(price: number): string {
  return totalRow({
    row: 'table-success order-match-final',
    name: '<i class="fas fa-calculator me-2"></i>최종 금액', nameLook: ' order-match-final-name',
    sum: formatNumber(price), sumLook: ' text-success h5 mb-0 order-match-final-sum',
  });
}

/** 이미 낸 돈과 더 받을 돈. 더 받을 돈은 0원 밑으로 내려가지 않는다. */
function paymentRows(price: number, paid: PaidAmount): string {
  const left = Math.max(0, price - paid.amount);
  const label = escapeHtml(paid.label);
  const paidRow = paid.amount <= 0 ? '' : totalRow({
    row: 'table-info order-match-paid',
    name: `<i class="fas fa-credit-card me-2 text-info"></i>${label}`, nameLook: ' order-match-pay-name',
    sum: formatNumber(paid.amount), sumLook: ' text-info h6 mb-0 order-match-paid-sum',
  });
  if (paid.amount <= 0 && left <= 0) return paidRow;
  return paidRow + totalRow({
    row: 'table-warning order-match-left',
    name: `<i class="fas fa-money-bill-wave me-2 text-warning"></i>추가결제금액
                                                <small class="text-muted d-block order-match-left-how">
                                                    (최종 금액 - ${label})
                                                </small>`,
    nameLook: ' order-match-pay-name',
    sum: formatNumber(left), sumLook: ' text-warning h6 mb-0 order-match-left-sum',
  });
}

/** 배송비는 포함하기로 한 견적에서만 최종 금액에 더한다. */
export function totalRows(money: EstimateMoney, paid: PaidAmount): string {
  const base = money.totalBasePrice || 0;
  const extra = money.totalAdditionalPrice || 0;
  const coupon = money.coupon_discount || 0;
  const shipping = money.shipping_cost || 0;
  const estimate = base + extra - coupon;
  const price = money.shipping_included ? estimate + shipping : estimate;
  const estimateRow = totalRow({ row: 'table-info', name: '총 견적 금액', sum: formatNumber(estimate), sumLook: ' text-primary h6 mb-0' });
  return partRows(base, extra) + couponRow(coupon) + estimateRow + shippingRow(shipping) + finalRow(price) + paymentRows(price, paid);
}
