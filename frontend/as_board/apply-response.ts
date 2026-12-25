/** 저장한 답을 표와 카드에 옮겨 그린다. */
import { syncDateFieldVisuals } from './date-tiles';
import { setAsBlueprintCheckboxes, setAsPendingButtonState, setSalesDeliveryButtons } from './marks';
import { getCardForOrder, getTableRowForOrder } from './orders';

export function applyOrderUiFromResponse(orderId, data = {}, options = {}) {
  const updatedField = options.updatedField || '';
  const row = getTableRowForOrder(orderId);
  const card = getCardForOrder(orderId);
  const asPending = data.as_pending === true;
  const status = data.status || 'AS_RECEIVED';
  const statusLabel = data.status_label || (status === 'AS_COMPLETED' ? 'AS 완료' : 'AS 접수');
  const badgeClass = asPending
    ? 'erp-pro-badge erp-pro-badge--pending'
    : (status === 'AS_COMPLETED' ? 'erp-pro-badge erp-pro-badge--success' : 'erp-pro-badge erp-pro-badge--info');
  const badgeText = asPending ? '미결' : statusLabel;

  const rowBadge = row ? row.querySelector('.erp-as-status-cell .erp-pro-badge') : null;
  const cardBadge = card ? card.querySelector('.erp-as-status-badge') : null;
  const cardStageBadge = card ? card.querySelector('.foms-stage-badge[data-order-id]') : null;
  if (rowBadge) {
    rowBadge.textContent = badgeText;
    rowBadge.className = badgeClass;
  }
  if (cardBadge) {
    if (cardBadge.classList.contains('foms-stage-badge')) {
      cardBadge.textContent = badgeText;
      // 서버 규칙(as_stage_badge_modifier)과 한 벌: 완료면 --completed, 그 밖(접수·미결)은 --cs.
      // 예전엔 미결일 때만 --cs 를 켜서 방문일 저장 직후 'AS접수' 배지가 색을 잃고 사라졌다.
      cardBadge.classList.toggle('foms-stage-badge--cs', status !== 'AS_COMPLETED');
      cardBadge.classList.toggle('foms-stage-badge--completed', status === 'AS_COMPLETED');
    } else {
      cardBadge.textContent = badgeText;
      cardBadge.className = `erp-pro-badge erp-as-status-badge ${badgeClass.replace('erp-pro-badge ', '')}`;
    }
  }
  if (cardStageBadge && cardStageBadge !== cardBadge) {
    cardStageBadge.textContent = badgeText;
  }

  if (row) {
    const customerTd = row.querySelector('td:nth-child(7)');
    if (customerTd) customerTd.classList.toggle('erp-as-customer-cell--pending', asPending);
  }
  if (card) {
    card.classList.toggle('is-pending', asPending);
    const customerRow = card.querySelector('.erp-pro-order-card__body .erp-pro-order-card__row')
      || card.querySelector('.erp-as-mobile-card__head');
    if (customerRow) customerRow.classList.toggle('erp-as-customer-row--pending', asPending);
  }

  // 미결(as_pending)만 바꿀 때는 응답에 포함된 as_visit_date로 동기화하면 안 된다.
  // 서버 flat 컬럼이 비어 있는데 화면 입력에는 방문일이 있는 경우 syncVisitPendingButtons가 미결 버튼을 DOM에서 제거한다.
  if (updatedField !== 'as_pending' && Object.prototype.hasOwnProperty.call(data, 'as_visit_date')) {
    syncDateFieldVisuals(orderId, 'as_visit_date', data.as_visit_date || '');
  }
  if (Object.prototype.hasOwnProperty.call(data, 'as_completed_date')) {
    syncDateFieldVisuals(orderId, 'as_completed_date', data.as_completed_date || '');
  }
  if (Object.prototype.hasOwnProperty.call(data, 'sales_delivery')) {
    setSalesDeliveryButtons(orderId, data.sales_delivery === true);
  }
  if (Object.prototype.hasOwnProperty.call(data, 'as_blueprint')) {
    setAsBlueprintCheckboxes(orderId, data.as_blueprint === true);
  }

  setAsPendingButtonState(orderId, asPending);
}
