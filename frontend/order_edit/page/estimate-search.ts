/** 고객명으로 견적서를 찾아 이 주문과 매칭한다. */
import { html, type Html, setHtml } from '../../shell/html';
import { htmlAsWritten } from '../shared/html-as-written';
import { ORDER_ID } from '../shared/order-id';
import type { Estimate } from './matched-estimate-card';
import { loadMatchedEstimates } from './matched-estimates';
import { formatNumber } from './matched-payment';

interface Reply { success: boolean; message?: string }

function resultRow({ id, customer_name: customer, created_at: created, estimate_data: data }: Estimate): Html {
  return htmlAsWritten`
                    <div class="list-group-item">
                        <div class="d-flex justify-content-between align-items-start">
                            <div>
                                <h6 class="mb-1">${customer}</h6>
                                <small class="text-muted">생성일: ${String(created)}</small>
                                <div class="mt-2">
                                    <strong>총 견적: ${formatNumber(data.totalPrice || 0)}원</strong>
                                </div>
                            </div>
                            <div>
                                <button class="btn btn-sm btn-success match-estimate-to-order-btn" 
                                        data-estimate-id="${String(id)}">
                                    <i class="fas fa-link"></i> 매칭
                                </button>
                            </div>
                        </div>
                    </div>
                `;
}

async function match(id: number): Promise<void> {
  try {
    const response = await fetch('/api/wdcalculator/match-order', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ estimate_id: id, order_id: ORDER_ID }),
    });
    const data = await response.json() as Reply;
    if (!data.success) {
      alert(data.message || '매칭 중 오류가 발생했습니다.');
      return;
    }
    alert('견적과 주문이 매칭되었습니다.');
    void loadMatchedEstimates();
  } catch (error) {
    console.error('Error:', error);
    alert('매칭 중 오류가 발생했습니다.');
  }
}

function showResults(estimates: Estimate[]): void {
  const list = document.getElementById('matchEstimatesList');
  const results = document.getElementById('matchEstimatesResults');
  if (!list || !results) return;
  setHtml(list, estimates.length
    ? html`<div class="list-group">${estimates.map(resultRow)}</div>`
    : html`<p class="text-muted">검색 결과가 없습니다.</p>`);
  results.style.display = 'block';
  document.querySelectorAll<HTMLElement>('.match-estimate-to-order-btn').forEach((button) => {
    button.addEventListener('click', () => void match(parseInt(button.dataset.estimateId ?? '', 10)));
  });
}

async function search(): Promise<void> {
  const customer = document.querySelector<HTMLInputElement>('#matchCustomerName')?.value.trim();
  if (!customer) {
    alert('고객명을 입력해주세요.');
    return;
  }
  try {
    const response = await fetch(`/api/wdcalculator/search-estimates?customer_name=${encodeURIComponent(customer)}`);
    const data = await response.json() as Reply & { estimates: Estimate[] };
    if (data.success) showResults(data.estimates);
    else alert(data.message || '검색 중 오류가 발생했습니다.');
  } catch (error) {
    console.error('Error:', error);
    alert('검색 중 오류가 발생했습니다.');
  }
}

/** 다른 화면에 끼워 넣은 주문서에서는 움직이지 않는다. */
export function startEstimateSearch(): void {
  if (!document.getElementById('edit-order-page')) return;
  document.addEventListener('DOMContentLoaded', () => { // perf-ok: 문서마다 한 번만 울린다
    document.getElementById('searchEstimatesForMatchBtn')?.addEventListener('click', () => void search());
  });
}
