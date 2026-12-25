/** 미결 · 도면 · 영업 택배 표시를 두 곳에서 함께 바꾼다. */
import { findInOrderScopes, getCardForOrder, getDateInputsForOrder, getTableRowForOrder } from './orders';

export function setSalesDeliveryButtons(orderId, isActive) {
  findInOrderScopes(orderId, '.as-sales-delivery-btn').forEach((btn) => {
    btn.dataset.salesDeliveryActive = isActive ? '1' : '0';
    btn.textContent = `${isActive ? '☑' : '☐'} 영업/전달`;
    btn.classList.toggle('btn-warning', !!isActive);
    btn.classList.toggle('btn-outline-warning', !isActive);
  });
}

export function setAsBlueprintCheckboxes(orderId, isChecked) {
  findInOrderScopes(orderId, '.as-blueprint-checkbox').forEach((input) => {
    input.checked = !!isChecked;
  });
}

export function setAsPendingButtonState(orderId, asPending) {
  findInOrderScopes(orderId, '.as-pending-btn').forEach((btn) => {
    btn.dataset.asPending = asPending ? '1' : '0';
    // v2 하단 칩은 아이콘 + <span> 글자다 — textContent 로 덮으면 아이콘이 지워진다.
    const label = btn.querySelector('span');
    if (label) label.textContent = asPending ? '미결 해제' : '미결';
    else btn.textContent = asPending ? '미결 해제' : '미결';
    btn.title = asPending ? '미결 표시 해제' : '미결 표시';
    btn.classList.toggle('erp-as-pending-btn--active', !!asPending);
  });
}

/**
 * 모바일 v2 카드의 미결 버튼은 하단 빠른 작업 줄(footer) 칩이다(서버 렌더 조건 = 방문일 있음).
 * 방문 타일은 투명 date 입력이 통째로 덮으므로 거기에 레거시 절대배치 버튼을 붙이면
 * 눌리지 않는다 — 방문일이 생기고 없어질 때 footer 칩을 넣고 뺀다(템플릿과 같은 마크업).
 */
function syncV2FooterPendingButton(card, orderId, hasVisitDate) {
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
    // 템플릿 순서(사진 → 미결 → 전화 → 편집)를 지킨다.
    const photosBtn = actions.querySelector('.as-photos-btn');
    actions.insertBefore(btn, photosBtn ? photosBtn.nextSibling : actions.firstChild);
  }
  if (!hasVisitDate && existingBtn) {
    existingBtn.remove();
  }
}

export function syncVisitPendingButtons(orderId, hasVisitDate) {
  [getTableRowForOrder(orderId), getCardForOrder(orderId)].forEach((container) => {
    if (!container) return;
    if (container.classList.contains('erp-as-mobile-card--v2')) {
      syncV2FooterPendingButton(container, orderId, hasVisitDate);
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

/**
 * 미결 토글 낙관적 UI용 페이로드. 미결 해제 시 배지 문구는 완료일 입력 존재 여부로 추정한다.
 */
export function buildOptimisticAsPendingPayload(orderId, nextPending) {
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

/** 낙관적 적용 후 요청 실패 시 원래 표시로 되돌린다. */
export function revertAsPendingAfterFailedRequest(orderId, originallyPending) {
  if (originallyPending) {
    return { as_pending: true };
  }
  return buildOptimisticAsPendingPayload(orderId, false);
}
