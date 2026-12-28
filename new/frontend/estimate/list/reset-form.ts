/** 입력 칸을 비운다. 같은 손님의 견적을 이어서 적을 때와 아주 새로 적을 때 비우는 것이 다르다. */
import { html, setHtml } from '../../shell/html';
import { ensureBaseRows } from '../form/base-rows';
import { resetNotes } from '../form/notes';
import { DEFAULT_COUPON } from '../money/coupon';
import { calculateEstimate } from '../money/show-current';
import { calculateTotalEstimates } from '../money/show-total';
import { getEstimates, setDatabaseEstimateId, setEditingEstimateId } from '../state';

function field(selector: string): HTMLInputElement {
  return document.querySelector<HTMLInputElement>(selector)!;
}

/** 고객명과 쿠폰 · 배송비는 두고 견적 한 개의 칸만 비운다. */
export function resetFormKeepCustomer(): void {
  setEditingEstimateId(null);
  const customer = field('#customerName');
  customer.value = customer.value.trim() || customer.value;
  ensureBaseRows();
  // 휴대폰에서 담은 견적을 고치면 입력 칸이 목록 안에 있다가 목록과 함께 화면에서 떨어진다. 그때는 비울 칸이 없다.
  const options = document.getElementById('additionalOptionsContainer');
  if (options) options.textContent = '';
  resetNotes();
  const add = field('#addEstimateBtn');
  setHtml(add, html`<i class="fas fa-plus"></i> 견적 추가`);
  add.style.display = 'none';
  if (!getEstimates().length) field('#saveEstimateBtn').style.display = 'none';
  calculateEstimate();
  calculateTotalEstimates();
}

/** 저장을 마친 뒤처럼 모두 처음으로 되돌린다. */
export function resetFormToNew(): void {
  setDatabaseEstimateId(null);
  field('#customerName').value = '';
  setHtml(field('.header-primary h6'), html`<i class="fas fa-edit me-2"></i>견적 정보 입력`);
  document.getElementById('resetEstimateBtn')?.remove();
  field('#globalCouponValue').value = String(DEFAULT_COUPON);
  field('#shippingCost').value = '0';
  field('#shippingIncluded').checked = true;
  const unitPrice = field('#currentQuoteUnitPriceMeta');
  unitPrice.textContent = '';
  unitPrice.classList.add('text-muted');
  resetFormKeepCustomer();
}
