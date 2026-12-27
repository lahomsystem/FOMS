/** 저장된 견적을 계산기에 연다. 그 뒤로 저장하면 이 견적을 고친다. */
import { html, setHtml } from '../../shell/html';
import { generateEstimateId } from '../base/ids';
import { formatNumber } from '../base/numbers';
import type { EstimateData, EstimateItem, SavedEstimate } from '../base/types';
import { ensureBaseRows } from '../form/base-rows';
import { resetNotes } from '../form/notes';
import { renderEstimatesList } from '../list/render';
import { calculateEstimate } from '../money/show-current';
import { setDatabaseEstimateId, setEstimates } from '../state';

function field(selector: string): HTMLInputElement {
  return document.querySelector<HTMLInputElement>(selector)!;
}

/** 견적마다 비고를 적기 전에 저장한 견적은 묶음의 비고를 모두에게 넣는다. */
function itemsOf(data: EstimateData): EstimateItem[] {
  return data.estimates.map((item) => ({
    id: item.id ? String(item.id) : generateEstimateId(),
    productId: item.productId,
    productName: item.productName,
    displayName: item.displayName || `${item.productName || ''} ${formatNumber(Number(item.widthMm))}mm`,
    widthMm: item.widthMm,
    basePrice: item.basePrice,
    options: item.options || [],
    additionalPrice: item.additionalPrice || 0,
    totalPrice: item.totalPrice || 0,
    baseComponents: item.baseComponents || null,
    notes: item.notes || data.notes || '',
  }));
}

function showEditing(customer: string): void {
  const header = document.querySelector('.header-primary')!;
  const title = html`<i class="fas fa-edit me-2"></i>견적 수정: ${customer} <span class="badge bg-warning text-dark ms-2">수정모드</span>`;
  setHtml(header.querySelector('h6')!, title);
  if (document.getElementById('resetEstimateBtn')) return;
  const restart = document.createElement('button');
  restart.id = 'resetEstimateBtn';
  restart.className = 'btn btn-sm btn-light float-end';
  setHtml(restart, html`<i class="fas fa-undo"></i> 새 견적 작성`);
  restart.addEventListener('click', () => {
    if (confirm('현재 작성/수정 중인 내용을 초기화하고 새 견적을 작성하시겠습니까?')) location.reload();
  });
  header.append(restart);
}

export function openSavedEstimate(saved: SavedEstimate): void {
  const data: Partial<EstimateData> = saved.estimate_data || {};
  const customer = saved.customer_name ?? '';
  setDatabaseEstimateId(saved.id ?? null);
  showEditing(customer);
  field('#customerName').value = customer;
  field('#globalCouponValue').value = formatNumber(data.coupon_discount || 0);
  field('#shippingCost').value = formatNumber(data.shipping_cost || 0);
  // 빈 값(null)으로 저장된 견적은 끈 것으로 보고, 아예 안 적힌 옛 견적만 켠 것으로 본다.
  field('#shippingIncluded').checked = data.shipping_included === undefined || Boolean(data.shipping_included);
  resetNotes();
  setEstimates([]);
  if (!data.estimates?.length) return;

  setEstimates(itemsOf({ ...data, estimates: data.estimates }));
  renderEstimatesList();
  // 연 견적은 목록에서 골라 고친다. 입력 칸은 비워 두고 추가 단추도 감춘다.
  ensureBaseRows();
  field('#additionalOptionsContainer').textContent = '';
  field('#baseEstimateSection').style.display = 'none';
  const add = field('#addEstimateBtn');
  setHtml(add, html`<i class="fas fa-plus"></i> 견적 추가`);
  add.style.display = 'none';
  field('#saveEstimateBtn').style.display = 'block';
  calculateEstimate();
}
