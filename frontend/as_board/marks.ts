/** 미결 · 도면 · 영업 택배 표시를 두 곳에서 함께 바꾼다. */
import type { OrderAnswer } from './save-field';
import { findInOrderScopes, getCardForOrder, getDateInputsForOrder, getTableRowForOrder } from './orders';

export function setSalesDeliveryButtons(orderId: string, isActive: boolean): void {
  findInOrderScopes(orderId, '.as-sales-delivery-btn').forEach((btn) => {
    btn.dataset.salesDeliveryActive = isActive ? '1' : '0';
    btn.textContent = `${isActive ? '☑' : '☐'} 영업/전달`;
    btn.classList.toggle('btn-warning', isActive);
    btn.classList.toggle('btn-outline-warning', !isActive);
  });
}

export function setAsBlueprintCheckboxes(orderId: string, isChecked: boolean): void {
  findInOrderScopes<HTMLInputElement>(orderId, '.as-blueprint-checkbox').forEach((input) => {
    input.checked = isChecked;
  });
}

export function setAsPendingButtonState(orderId: string, asPending: boolean): void {
  findInOrderScopes(orderId, '.as-pending-btn').forEach((btn) => {
    btn.dataset.asPending = asPending ? '1' : '0';
    // 휴대폰 카드의 단추는 그림과 글이 따로다. 글만 바꿔야 그림이 남는다.
    const label = btn.querySelector('span');
    if (label) label.textContent = asPending ? '미결 해제' : '미결';
    else btn.textContent = asPending ? '미결 해제' : '미결';
    btn.title = asPending ? '미결 표시 해제' : '미결 표시';
    btn.classList.toggle('erp-as-pending-btn--active', asPending);
  });
}

/** 휴대폰 카드의 미결 단추는 맨 아래 줄에 있다. 방문일이 생기면 넣고 없어지면 뺀다. 모양은 템플릿과 같다. */
function syncV2FooterPendingButton(card: Element, hasVisitDate: boolean): void {
  const actions = card.querySelector('.erp-as-mobile-card__actions');
  if (!actions) return;
  const existingBtn = actions.querySelector('.as-pending-btn');
  if (hasVisitDate && !existingBtn) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'erp-as-mobile-card__action erp-as-mobile-card__action--pending erp-as-pending-btn as-pending-btn';
    btn.dataset.asPending = '0';
    btn.title = '미결 표시';
    const icon = document.createElement('i');
    icon.className = 'fas fa-circle-exclamation';
    icon.setAttribute('aria-hidden', 'true');
    const label = document.createElement('span');
    label.textContent = '미결';
    btn.appendChild(icon);
    btn.appendChild(label);
    // 차례는 사진, 미결, 전화, 편집이다.
    const photosBtn = actions.querySelector('.as-photos-btn');
    actions.insertBefore(btn, photosBtn ? photosBtn.nextSibling : actions.firstChild);
  }
  if (!hasVisitDate && existingBtn) {
    existingBtn.remove();
  }
}

export function syncVisitPendingButtons(orderId: string, hasVisitDate: boolean): void {
  [getTableRowForOrder(orderId), getCardForOrder(orderId)].forEach((container) => {
    if (!container) return;
    if (container.classList.contains('erp-as-mobile-card--v2')) {
      syncV2FooterPendingButton(container, hasVisitDate);
      return;
    }
    const visitContainer = container.querySelector('.erp-as-visit-cell');
    if (!visitContainer) return;
    const existingBtn = visitContainer.querySelector('.as-pending-btn');
    if (hasVisitDate && !existingBtn) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'erp-as-pending-btn as-pending-btn';
      btn.dataset.orderId = orderId;
      btn.dataset.asPending = '0';
      btn.title = '미결 표시';
      btn.textContent = '미결';
      visitContainer.appendChild(btn);
    }
    if (!hasVisitDate && existingBtn) {
      existingBtn.remove();
    }
  });
}

/** 답이 오기 전에 먼저 그릴 값. 미결을 풀면 완료일이 있는지 보고 배지 글을 정한다. */
export function buildOptimisticAsPendingPayload(orderId: string, nextPending: boolean): OrderAnswer {
  if (nextPending) {
    return { as_pending: true };
  }
  const completedInput = getDateInputsForOrder(orderId, 'as_completed_date')[0];
  const hasCompleted = !!(completedInput && completedInput.value);
  if (hasCompleted) {
    return { as_pending: false, status: 'AS_COMPLETED', status_label: 'AS 완료' };
  }
  return { as_pending: false, status: 'AS_RECEIVED', status_label: 'AS 접수' };
}
