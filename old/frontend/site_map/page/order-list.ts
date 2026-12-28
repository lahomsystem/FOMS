/** 오른쪽 주문 목록을 그리고 고른 주문을 표시한다. */
import { html, setHtml, NOTHING, type Html } from '../../shell/html';
import { listen } from '../../shell/listen';
import { closeOrderDetail, loadOrderDetail } from '../phone-sheet/detail';
import { openAddressEdit } from './address-edit';
import { isAsMap, isShipMap } from './filters';
import { openMapManagerEdit } from './manager-edit';
import { toggleAsCardChart } from './order-detail';
import { selectedOrderId, setSelectedOrderId, STATUS_NAMES, type ListOrder } from './state';

/** 좌표를 얻은 형편에 따라 달라지는 카드 모양. */
interface AddressLook {
  cardClass: string;
  buttonClass: string;
  buttonTitle: string;
  badge: Html;
}

const FAILED: AddressLook = {
  cardClass: 'geocode-failed',
  buttonClass: 'btn-outline-danger',
  buttonTitle: '주소 오류 - 수정 필요',
  badge: html`<span class="geocode-failed-badge"><i class="fas fa-exclamation-triangle"></i> 주소오류</span>`,
};
const PENDING: AddressLook = {
  cardClass: 'geocode-pending',
  buttonClass: 'btn-outline-warning',
  buttonTitle: '변환 중',
  badge: html`<span class="geocode-pending-badge"><i class="fas fa-hourglass-half"></i> 변환 중</span>`,
};
const FOUND: AddressLook = {
  cardClass: '',
  buttonClass: 'btn-outline-secondary',
  buttonTitle: '주소 수정',
  badge: NOTHING,
};

function addressLook(order: ListOrder): AddressLook {
  if (order.conversion_status === 'failed') return FAILED;
  return order.conversion_status === 'pending' ? PENDING : FOUND;
}

function ddayHtml(dday: number): Html {
  if (dday < 0) return html`<span class="as-dday as-dday--overdue">${-dday}일 지남</span>`;
  if (dday === 0) return html`<span class="as-dday as-dday--imminent">D-DAY</span>`;
  if (dday <= 3) return html`<span class="as-dday as-dday--imminent">D-${dday}</span>`;
  return html`<span class="as-dday">D-${dday}</span>`;
}

/** AS 방문일. 지났거나 사흘 안으로 다가오면 눈에 띄게 적는다. */
function asVisitValueHtml(order: ListOrder): Html {
  if (!order.as_visit_date) return html`<span class="as-visit-undecided">미정</span>`;
  if (order.as_visit_dday == null) return html`${order.as_visit_date}`;
  return html`${order.as_visit_date} ${ddayHtml(order.as_visit_dday)}`;
}

function infoRow(label: string, value: string | Html | null | undefined): Html {
  return html`
    <div class="order-info-row">
      <span class="order-info-label">${label}</span>
      <span class="order-info-value">${value || '-'}</span>
    </div>`;
}

function customerRows(order: ListOrder): Html {
  return html`
    <div class="order-info-row order-info-row--manager">
      <span class="order-info-label">고객:</span>
      <span class="order-info-value">${order.customer_name || '-'}</span>
    </div>
    ${infoRow('연락처:', order.phone)}`;
}

function addressRow(order: ListOrder): Html {
  const look = addressLook(order);
  return html`
    <div class="order-info-row">
      <span class="order-info-label">주소:</span>
      <span class="order-info-value">${order.address || '-'}</span>
      <button class="btn btn-sm ${look.buttonClass} btn-edit-address" data-map-action="edit-address" title="${look.buttonTitle}"><i class="fas fa-edit"></i></button>
    </div>`;
}

/** AS 카드의 본문. 실측 시간과 담당자는 AS 와 상관없어 적지 않는다. */
function asOrderRowsHtml(order: ListOrder): Html {
  const available = order.as_availability_label
    ? html`<span class="as-avail-chip">${order.as_availability_label}</span>`
    : html`<span class="as-avail-unknown">미기입</span>`;
  return html`
    ${customerRows(order)}
    ${addressRow(order)}
    ${infoRow('AS 내용:', order.as_content_preview)}
    ${order.as_recent_log_preview ? infoRow('최근 기록:', order.as_recent_log_preview) : NOTHING}
    ${infoRow('방문일:', asVisitValueHtml(order))}
    ${infoRow('가능시간:', available)}`;
}

function orderRowsHtml(order: ListOrder): Html {
  return html`
    ${customerRows(order)}
    <div class="order-info-row">
      <span class="order-info-label">${isShipMap ? '시공 시간:' : '실측 시간:'}</span>
      <span class="order-info-value fw-bold text-primary">${order.measurement_time || '-'}</span>
    </div>
    ${addressRow(order)}
    ${infoRow('제품:', order.product)}
    <div class="order-info-row">
      <span class="order-info-label">담당자:</span>
      <span class="order-info-value map-manager-name" data-order-id="${order.id}">${order.manager_name || '-'}</span>
      <button class="btn btn-sm btn-outline-primary btn-map-assign-manager" data-map-action="edit-manager" data-order-id="${order.id}" title="담당자 지정"><i class="fas fa-user-edit"></i></button>
    </div>`;
}

/** 카드 머리 오른쪽. AS 지도에는 주문 상태 대신 AS 묶음을 적는다. */
function headerRightHtml(order: ListOrder): Html {
  if (!isAsMap) {
    return html`<span class="order-status status-badge status-${order.status}">${getStatusText(order.status)}</span>`;
  }
  const paid = order.as_billing_badge === 'paid' ? html`<span class="as-billing-badge-paid">유상</span>` : NOTHING;
  return html`<span class="as-card-badges">${paid}<span class="as-bucket-badge as-bucket-badge--${order.as_bucket || 'unassigned'}">${order.as_bucket_label || '-'}</span></span>`;
}

function cardHtml(order: ListOrder): Html {
  const look = addressLook(order);
  return html`
    <div class="order-item ${look.cardClass} ${selectedOrderId === order.id ? 'selected' : ''}" data-map-action="select" data-order-id="${order.id}">
      <div class="order-item-header">
        <span class="order-id">#${order.id}</span>
        ${look.badge}
        ${headerRightHtml(order)}
      </div>
      <div class="order-info">${isAsMap ? asOrderRowsHtml(order) : orderRowsHtml(order)}</div>
    </div>`;
}

export function updateOrderList(orders: ListOrder[] | null | undefined): void {
  const container = document.getElementById('order-list-content')!;
  if (!Array.isArray(orders) || orders.length === 0) {
    setHtml(container, html`
      <div class="empty-state">
        <i class="fas fa-map-marked-alt"></i>
        <p>표시할 주문이 없습니다.</p>
      </div>`);
    return;
  }
  setHtml(container, html`${orders.map(cardHtml)}`);
}

export function selectOrder(orderId: number): void {
  setSelectedOrderId(orderId);
  document.querySelectorAll<HTMLElement>('.order-item').forEach((item) => {
    item.classList.toggle('selected', Number(item.dataset.orderId) === orderId);
  });
  // AS 지도에서는 상세 칸을 열지 않고 카드 아래에 회차 기록을 펼친다.
  if (isAsMap) void toggleAsCardChart(orderId);
  else void loadOrderDetail(orderId);
}

function getStatusText(status: string | null | undefined): string {
  return STATUS_NAMES[status ?? ''] || String(status);
}

function pressCard(event: Event): void {
  const pressed = (event.target as Element).closest<HTMLElement>('[data-map-action]');
  const card = pressed?.closest<HTMLElement>('.order-item');
  if (!pressed || !card) return;
  const orderId = Number(card.dataset.orderId);
  if (pressed.dataset.mapAction === 'select') {
    selectOrder(orderId);
    return;
  }
  event.stopPropagation();
  if (pressed.dataset.mapAction === 'edit-address') openAddressEdit(orderId);
  else openMapManagerEdit(pressed, orderId);
}

/** 목록의 카드와 단추, 상세 닫기 단추를 누를 수 있게 한다. */
export function startOrderList(root: HTMLElement, leaving: AbortSignal): void {
  listen(leaving, root.querySelector('#order-list-content')!, 'click', pressCard);
  // 휴대폰에서는 상세 칸이 root 밖으로 옮겨 다니므로 상세 칸에 직접 단다.
  listen(leaving, root.querySelector('#order-detail-panel')!, 'click', (event) => {
    if ((event.target as Element).closest('[data-map-action="close-detail"]')) closeOrderDetail();
  });
}
