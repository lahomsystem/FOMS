/** 저장한 답을 표와 카드에 옮겨 그린다. */
import { syncDateFieldVisuals } from './date-tiles';
import { setAsBlueprintCheckboxes, setAsPendingButtonState, setSalesDeliveryButtons } from './marks';
import { getCardForOrder, getTableRowForOrder } from './orders';
import type { OrderAnswer } from './save-field';

interface StatusLook {
  isCompleted: boolean;
  text: string;
  color: string;
}

function statusLook(data: OrderAnswer): StatusLook {
  const status = data.status || 'AS_RECEIVED';
  const isCompleted = status === 'AS_COMPLETED';
  if (data.as_pending === true) return { isCompleted, text: '미결', color: 'erp-pro-badge--pending' };
  return {
    isCompleted,
    text: data.status_label || (isCompleted ? 'AS 완료' : 'AS 접수'),
    color: isCompleted ? 'erp-pro-badge--success' : 'erp-pro-badge--info',
  };
}

/** 단계 배지는 완료면 완료 색, 그 밖(접수 · 미결)은 CS 색이다. 처음 그릴 때 서버가 쓰는 규칙과 같다. */
function paintCardBadge(badge: Element, look: StatusLook): void {
  badge.textContent = look.text;
  if (badge.classList.contains('foms-stage-badge')) {
    badge.classList.toggle('foms-stage-badge--cs', !look.isCompleted);
    badge.classList.toggle('foms-stage-badge--completed', look.isCompleted);
  } else {
    badge.className = `erp-pro-badge erp-as-status-badge ${look.color}`;
  }
}

function paintRow(row: Element, look: StatusLook, asPending: boolean): void {
  const badge = row.querySelector('.erp-as-status-cell .erp-pro-badge');
  if (badge) {
    badge.textContent = look.text;
    badge.className = `erp-pro-badge ${look.color}`;
  }
  row.querySelector('td:nth-child(7)')?.classList.toggle('erp-as-customer-cell--pending', asPending);
}

function paintCard(card: Element, look: StatusLook, asPending: boolean): void {
  const badge = card.querySelector('.erp-as-status-badge');
  const stageBadge = card.querySelector('.foms-stage-badge[data-order-id]');
  if (badge) paintCardBadge(badge, look);
  if (stageBadge && stageBadge !== badge) stageBadge.textContent = look.text;
  card.classList.toggle('is-pending', asPending);
  const customerRow =
    card.querySelector('.erp-pro-order-card__body .erp-pro-order-card__row') ||
    card.querySelector('.erp-as-mobile-card__head');
  customerRow?.classList.toggle('erp-as-customer-row--pending', asPending);
}

/** 답에 들어 있는 값만 옮긴다. */
function paintSavedValues(orderId: string, data: OrderAnswer, updatedField: string): void {
  // 미결만 바꾼 답의 방문일은 쓰지 않는다. 비어서 오면 방금 누른 미결 단추가 화면에서 사라진다.
  if (updatedField !== 'as_pending' && 'as_visit_date' in data) {
    syncDateFieldVisuals(orderId, 'as_visit_date', data.as_visit_date || '');
  }
  if ('as_completed_date' in data) syncDateFieldVisuals(orderId, 'as_completed_date', data.as_completed_date || '');
  if ('sales_delivery' in data) setSalesDeliveryButtons(orderId, data.sales_delivery === true);
  if ('as_blueprint' in data) setAsBlueprintCheckboxes(orderId, data.as_blueprint === true);
}

export function applyOrderUiFromResponse(
  orderId: string,
  data: OrderAnswer = {},
  options: { updatedField?: string } = {},
): void {
  const asPending = data.as_pending === true;
  const look = statusLook(data);
  const row = getTableRowForOrder(orderId);
  const card = getCardForOrder(orderId);
  if (row) paintRow(row, look, asPending);
  if (card) paintCard(card, look, asPending);
  paintSavedValues(orderId, data, options.updatedField || '');
  setAsPendingButtonState(orderId, asPending);
}
