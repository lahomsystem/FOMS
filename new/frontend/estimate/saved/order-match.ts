/** 저장된 견적을 같은 손님의 주문과 잇는다. 주문이 여럿이면 고르게 한다. */
import { html, setHtml, type Html } from '../../shell/html';
import type { Answer } from '../base/answer';
import type { Id } from '../base/types';

interface FoundOrder {
  id: Id;
  customer_name?: string | null;
  phone?: string | null;
  product?: string | null;
  status?: string | null;
}

type PageWithModal = Window & { bootstrap: { Modal: new (element: Element) => { show(): void; hide(): void } } };

/** 서버가 거절해도 답에 까닭이 적혀 오므로 상태 번호는 보지 않는다. */
async function ask<T extends object>(url: string, options?: RequestInit): Promise<T & Answer> {
  return await (await fetch(url, options)).json() as T & Answer;
}

async function linkOrder(estimateId: number, orderId: Id): Promise<void> {
  try {
    const answer = await ask('/api/wdcalculator/match-order', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ estimate_id: estimateId, order_id: orderId }),
    });
    alert(answer.success ? '견적과 주문이 매칭되었습니다.' : answer.message || '매칭 중 오류가 발생했습니다.');
  } catch (error) {
    console.error('견적을 주문과 잇지 못했습니다.', error);
    alert('매칭 중 오류가 발생했습니다.');
  }
}

function orderHtml(estimateId: number, order: FoundOrder): Html {
  return html`
    <button type="button" class="list-group-item list-group-item-action select-order-btn" data-estimate-id="${estimateId}" data-order-id="${order.id}">
      <div class="d-flex justify-content-between">
        <div>
          <strong>주문 #${order.id}</strong><br>
          <small>고객명: ${order.customer_name}</small><br>
          <small>전화번호: ${order.phone}</small><br>
          <small>제품: ${order.product}</small><br>
          <small>상태: ${order.status}</small>
        </div>
      </div>
    </button>`;
}

function chooseOrder(estimateId: number, orders: readonly FoundOrder[]): void {
  document.getElementById('orderSelectionModal')?.remove();
  const holder = document.createElement('div');
  setHtml(holder, html`
    <div class="modal fade" id="orderSelectionModal" tabindex="-1">
      <div class="modal-dialog modal-lg modal-fullscreen-md-down"><div class="modal-content">
        <div class="modal-header">
          <h5 class="modal-title">주문 선택</h5>
          <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
        </div>
        <div class="modal-body"><div class="list-group">${orders.map((order) => orderHtml(estimateId, order))}</div></div>
      </div></div>
    </div>`);
  const dialog = holder.firstElementChild!;
  document.body.append(dialog);
  const modal = new (window as unknown as PageWithModal).bootstrap.Modal(dialog);
  modal.show();
  dialog.querySelectorAll('.select-order-btn').forEach((button, i) => {
    button.addEventListener('click', () => {
      void linkOrder(estimateId, orders[i]!.id);
      modal.hide();
    });
  });
}

export async function matchOrder(estimateId: number, customerName: string): Promise<void> {
  try {
    const answer = await ask<{ orders: FoundOrder[] }>(`/api/wdcalculator/search-orders?customer_name=${encodeURIComponent(customerName)}`);
    if (!answer.success) alert(answer.message || '주문 검색 중 오류가 발생했습니다.');
    else if (!answer.orders.length) alert('해당 고객명의 주문이 없습니다.');
    else if (answer.orders.length === 1) await linkOrder(estimateId, answer.orders[0]!.id);
    else chooseOrder(estimateId, answer.orders);
  } catch (error) {
    console.error('주문을 찾지 못했습니다.', error);
    alert('주문 검색 중 오류가 발생했습니다.');
  }
}
