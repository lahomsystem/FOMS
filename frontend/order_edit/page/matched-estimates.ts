/** 계산기 탭을 열면 이 주문과 매칭된 견적서를 보여 주고, 고치러 가거나 매칭을 푼다. */
import { html, type Html, setHtml } from '../../shell/html';
import { ORDER_ID } from '../shared/order-id';
import { estimateCard, type Estimate } from './matched-estimate-card';
import { resolvePayment } from './matched-payment';

interface EstimatesReply {
  success: boolean;
  estimates?: Estimate[];
  order_payment?: unknown;
  order_payment_amount?: unknown;
  order_payment_label?: string;
}

const NONE = html`<p class="text-muted">매칭된 견적이 없습니다.</p>`;
const FAILED = html`<p class="text-danger">견적을 불러오는 중 오류가 발생했습니다.</p>`;

function showInList(content: Html): void {
  const list = document.getElementById('matchedEstimatesList');
  if (list) setHtml(list, content);
}

/** 단추에 적힌 견적 번호를 읽는다. 없으면 알리고 빈 글을 돌려준다. */
function estimateIdOf(event: Event): string {
  event.preventDefault();
  event.stopPropagation();
  const id = (event.currentTarget as HTMLElement).dataset.estimateId ?? '';
  if (!id) alert('견적 ID를 찾을 수 없습니다.');
  return id;
}

function goToEdit(event: Event): void {
  const id = estimateIdOf(event);
  if (id) window.location.href = `/wdcalculator?estimate_id=${id}&order_id=${ORDER_ID}`;
}

/** 저장할 때 풀린 견적 번호가 다시 실려 가지 않게, 들고 있던 주문 값에서도 지운다. */
function forgetEstimate(id: string): void {
  const meta = window.__erpLastStructuredData?.meta;
  if (meta && Number(meta.wdc_estimate_id) === Number(id)) delete meta.wdc_estimate_id;
}

async function unmatch(event: Event): Promise<void> {
  const id = estimateIdOf(event);
  if (!id || !confirm('이 견적과 주문의 매칭을 해제할까요?\n(견적 데이터는 삭제되지 않습니다.)')) return;
  try {
    const response = await fetch('/api/wdcalculator/unmatch-order', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ estimate_id: Number(id), order_id: ORDER_ID }),
    });
    const data = await response.json() as { success: boolean; message?: string };
    if (!data.success) {
      alert(data.message || '매칭 해제 중 오류가 발생했습니다.');
      return;
    }
    forgetEstimate(id);
    void loadMatchedEstimates();
  } catch (error) {
    console.error('Error:', error);
    alert('매칭 해제 중 오류가 발생했습니다.');
  }
}

function showEstimates(estimates: Estimate[], payment: unknown): void {
  if (!estimates.length) {
    showInList(NONE);
    return;
  }
  const paid = resolvePayment(payment);
  showInList(html`${estimates.map((estimate) => estimateCard(estimate, paid))}`);
  document.querySelectorAll('.edit-estimate-from-order-btn').forEach((button) => button.addEventListener('click', goToEdit));
  document.querySelectorAll('.unmatch-estimate-from-order-btn').forEach((button) => button.addEventListener('click', (event) => void unmatch(event)));
}

export async function loadMatchedEstimates(): Promise<void> {
  try {
    const response = await fetch(`/api/wdcalculator/order-estimates/${ORDER_ID}`);
    const data = await response.json() as EstimatesReply;
    if (data.success) {
      showEstimates(data.estimates || [], data.order_payment || { amount: data.order_payment_amount, label: data.order_payment_label });
    } else {
      showInList(NONE);
    }
  } catch (error) {
    console.error('Error:', error);
    showInList(FAILED);
  }
}

/** 다른 화면에 끼워 넣은 주문서에서는 움직이지 않는다. */
export function startMatchedEstimates(): void {
  if (!document.getElementById('edit-order-page')) return;
  document.addEventListener('DOMContentLoaded', () => { // perf-ok: 문서마다 한 번만 울린다
    document.getElementById('calculator-tab')?.addEventListener('shown.bs.tab', () => void loadMatchedEstimates());
  });
}
