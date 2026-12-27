/** 견적 저장 단추. */
import { html, NOTHING, setHtml } from '../../shell/html';
import type { Answer } from '../base/answer';
import { textOf } from '../base/answer';
import { generateEstimateId } from '../base/ids';
import type { EstimateData, EstimateItem, Id } from '../base/types';
import { collectNotes } from '../form/notes';
import { getCouponValue } from '../money/coupon';
import { collectCurrentEstimate } from '../money/show-current';
import { computeTotals } from '../money/totals';
import { getDatabaseEstimateId, getEstimates, setDatabaseEstimateId } from '../state';
import { refreshAfterSave } from './after-save';

/** 목록이 비었으면 지금 적는 견적 하나를 저장한다. */
function estimatesToSave(): EstimateItem[] | null {
  const listed = getEstimates();
  if (listed.length) return listed;
  const current = collectCurrentEstimate();
  if (!current) {
    alert('저장할 견적이 없습니다. 먼저 견적을 계산해주세요.');
    return null;
  }
  return [{ ...current, id: generateEstimateId() }];
}

function estimateData(estimates: EstimateItem[]): EstimateData {
  const coupon = getCouponValue();
  const shipping = parseFloat((document.querySelector<HTMLInputElement>('#shippingCost')?.value ?? '').replace(/,/g, '')) || 0;
  const included = document.querySelector<HTMLInputElement>('#shippingIncluded')?.checked ?? true;
  const { totalBasePrice, totalAdditionalPrice, totalPrice } = computeTotals(estimates, coupon, shipping, included);
  return {
    estimates,
    totalBasePrice,
    totalAdditionalPrice,
    totalPrice,
    coupon_discount: Math.max(0, coupon),
    shipping_cost: shipping,
    shipping_included: included,
    notes: collectNotes(),
  };
}

function collectData(estimates: EstimateItem[]): EstimateData | null {
  try {
    return estimateData(estimates);
  } catch (error) {
    console.error('견적을 셈하지 못했습니다.', error);
    alert(textOf(error, String(error)));
    return null;
  }
}

async function postEstimate(body: object): Promise<Answer & { estimate_id?: Id }> {
  const response = await fetch('/api/wdcalculator/save-estimate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  // 거절당해도 까닭이 답에 적혀 오므로 상태 번호는 보지 않는다.
  return await response.json() as Answer & { estimate_id?: Id };
}

async function save(button: HTMLButtonElement): Promise<void> {
  const customer = document.querySelector<HTMLInputElement>('#customerName')?.value.trim();
  if (!customer) {
    alert('고객명을 입력해주세요.');
    return;
  }
  const estimates = estimatesToSave();
  const data = estimates && collectData(estimates);
  if (!data) return;

  const orderId = new URLSearchParams(window.location.search).get('order_id');
  const order = orderId ? { order_id: orderId } : {};
  const body = { estimate_id: getDatabaseEstimateId(), customer_name: customer, estimate_data: { ...data, ...order }, ...order };
  const label = Array.from(button.childNodes);
  const release = (): void => {
    button.disabled = false;
    setHtml(button, NOTHING);
    button.append(...label);
  };
  button.disabled = true;
  setHtml(button, html`<i class="fas fa-spinner fa-spin"></i> 저장 중...`);
  try {
    const answer = await postEstimate(body);
    release();
    if (!answer.success) {
      alert(answer.message || '견적 저장 중 오류가 발생했습니다.');
      return;
    }
    alert(answer.message);
    // 주문에서 열었으면 그 견적을 이어서 고친다.
    if (orderId && answer.estimate_id) setDatabaseEstimateId(answer.estimate_id);
    else refreshAfterSave(answer.estimate_id || null);
  } catch (error) {
    release();
    console.error('견적을 저장하지 못했습니다.', error);
    alert('견적 저장 중 오류가 발생했습니다.');
  }
}

export function startSaveButton(): void {
  const button = document.querySelector<HTMLButtonElement>('#saveEstimateBtn');
  button?.addEventListener('click', () => void save(button));
}
