/** 핀을 누르면 뜨는 창. */
import { NOTHING, html, setHtml } from '../../shell/html';
import type { Html } from '../../shell/html';
import { asBucketColor, asVisitHtml, asVisitShort, isAsPoint, statusColor } from './marker-theme';
import { onRouteCalcAction, routeCalcBtnLabel } from './route-calc';
import { kakaoMaps } from './sdk';
import type { LatLng, LatLngBounds } from './sdk';
import {
  DUPLICATE_EXPAND_MAX_LEVEL,
  POPUP_ZINDEX,
  isMobileView,
  openOrderDetailFromPopup,
  state,
} from './state';
import type { MapOrder, MapPin } from './state';

/** 창이 지도 가장자리에서 떨어져 있어야 하는 만큼(px). */
const EDGE_GAP = 8;

export function closePopup(): void {
  if (state.popup) { state.popup.setMap(null); state.popup = null; }
}

/** 창 안에서 굴리고 끄는 일이 지도로 새지 않게 막는다. 창 안의 스크롤과 단추는 그대로 된다. */
function guardPopupEvents(el: HTMLElement): void {
  ['wheel', 'mousedown', 'touchstart', 'dblclick'].forEach(function (type) {
    el.addEventListener(type, function (e) { e.stopPropagation(); });
  });
}

/** 정해진 폭에서 삐져나온 만큼. 앞으로 나갔으면 0 보다 작다. */
function overhang(start: number, end: number, min: number, max: number): number {
  if (start < min) return start - min;
  return end > max ? end - max : 0;
}

/** 창이 지도 밖으로 잘리면 잘린 만큼만 지도를 민다. 휴대폰은 창이 화면에 맞춰 떠서 밀지 않는다. */
function panPopupIntoView(el: HTMLElement): void {
  if (isMobileView()) return;
  if (!state.popup || !state.map || !state.mapEl || !el.isConnected) return;
  try {
    const p = el.getBoundingClientRect();
    const c = state.mapEl.getBoundingClientRect();
    const dx = overhang(p.left, p.right, c.left + EDGE_GAP, c.right - EDGE_GAP);
    const dy = overhang(p.top, p.bottom, c.top + EDGE_GAP, c.bottom - EDGE_GAP);
    if (dx || dy) state.map.panBy(dx, dy);
  } catch (e) { /* 지도를 못 밀어도 창은 떠 있다 */ }
}

function mountPopup(el: HTMLElement, position: LatLng): void {
  guardPopupEvents(el);
  state.popup = new (kakaoMaps().CustomOverlay)({
    map: state.map, position: position, content: el,
    xAnchor: 0.5, yAnchor: 1.15, zIndex: POPUP_ZINDEX
  });
  setTimeout(function () { panPopupIntoView(el); }, 0);
}

interface PopupParts {
  title: string;
  body: Html;
  /** 길 재기 단추가 출발이나 도착으로 삼을 주문. */
  routeOrder: MapOrder;
  mainButton: { name: string; text: string; act: () => void };
}

function onClick(el: HTMLElement, selector: string, act: () => void): void {
  el.querySelector(selector)?.addEventListener('click', act);
}

/** 제목 · 내용 · 아래 단추 둘을 갖춘 창을 만든다. */
function buildPopup({ title, body, routeOrder, mainButton }: PopupParts): HTMLElement {
  const el = document.createElement('div');
  el.className = 'foms-kmap-popup';
  setHtml(el, html`
    <div class="foms-kmap-popup__head">
      <strong>${title}</strong>
      <button type="button" class="foms-kmap-popup__close" aria-label="닫기">&times;</button>
    </div>
    ${body}
    <div class="foms-kmap-popup__actions${isMobileView() ? ' foms-kmap-popup__actions--m' : ''}">
      <button type="button" class="btn btn-sm btn-outline-danger foms-kmap-popup__route">${routeCalcBtnLabel(routeOrder)}</button>
      <button type="button" class="btn btn-sm btn-primary ${mainButton.name}">${mainButton.text}</button>
    </div>`);
  onClick(el, '.foms-kmap-popup__close', closePopup);
  onClick(el, `.${mainButton.name}`, mainButton.act);
  onClick(el, '.foms-kmap-popup__route', () => {
    closePopup();
    onRouteCalcAction(routeOrder);
  });
  return el;
}

/** 휴대폰은 상세가 화면을 다 덮으므로 창을 먼저 닫는다. */
function showDetail(orderId: number | string): void {
  if (isMobileView()) closePopup();
  openOrderDetailFromPopup(orderId);
}

function row(label: string, value: Html | string | null | undefined): Html {
  return html`<tr><th>${label}</th><td>${value || '-'}</td></tr>`;
}

function rowIfAny(label: string, value: string | null | undefined): Html {
  return value ? row(label, value) : NOTHING;
}

function asRows(m: MapOrder): Html[] {
  return [
    row('고객명', m.customer_name),
    row('연락처', m.phone),
    row('주소', m.address),
    row('분류', html`<span style="color:${asBucketColor(m)};font-weight:700">${m.as_bucket_label || '-'}</span>`),
    row('방문일', asVisitHtml(m)),
    rowIfAny('AS 내용', m.as_content_preview),
    rowIfAny('최근 기록', m.as_recent_log_preview),
    row('유무상', m.as_billing_text),
    rowIfAny('가능시간', m.as_availability_label),
    row('AS 접수일', m.as_received_date),
  ];
}

function orderRows(m: MapOrder): Html[] {
  return [
    row('고객명', m.customer_name),
    row('담당자', m.manager_name),
    row('연락처', m.phone),
    row('주소', m.address),
    row('제품', m.product),
    html`<tr><th>상태</th><td style="color:${statusColor(m)}">${m.status || '-'}</td></tr>`,
    rowIfAny('가능시간', m.as_availability_label),
    row('접수일', m.received_date),
    row('좌표', `${Number(m.latitude).toFixed(6)}, ${Number(m.longitude).toFixed(6)}`),
  ];
}

function orderTable(m: MapPin): Html {
  return html`
    <table class="foms-kmap-popup__table">
      ${isAsPoint(m) ? asRows(m) : orderRows(m)}
      ${rowIfAny('중복', m.__dupSize > 1 ? `${m.__dupSize}건 같은 주소` : null)}
    </table>`;
}

/** 휴대폰에서 보이는 짧은 카드. 나머지는 상세에서 본다. */
function phoneCard(m: MapPin): Html {
  const [color, chip, when] = isAsPoint(m)
    ? [asBucketColor(m), m.as_bucket_label, html`방문일 ${asVisitHtml(m)}`]
    : [statusColor(m), m.status, html`${m.measurement_time || '실측 시간 미정'}`];
  return html`
    <div class="foms-kmap-popup__m-body">
      <div class="foms-kmap-popup__m-name">
        <span class="foms-kmap-popup__m-cust">${m.customer_name || '-'}</span>
        <span class="foms-kmap-popup__m-chip" style="color:${color}">${chip || '-'}</span>
      </div>
      <div class="foms-kmap-popup__m-meta">${when}${m.__dupSize > 1 ? ` · 같은 주소 ${m.__dupSize}건` : ''}</div>
      <div class="foms-kmap-popup__m-addr" title="${m.address || '-'}">${m.address || '-'}</div>
    </div>`;
}

export function openPopup(m: MapPin, position: LatLng): void {
  closePopup();
  mountPopup(buildPopup({
    title: `주문 #${m.id}`,
    body: isMobileView() ? phoneCard(m) : orderTable(m),
    routeOrder: m,
    mainButton: { name: 'foms-kmap-popup__detail', text: '주문 상세 보기', act: () => showDetail(m.id) },
  }), position);
}

function groupRow(m: MapPin): Html {
  const when = isAsPoint(m) ? asVisitShort(m) : m.measurement_time;
  return html`
    <div class="foms-kmap-popup__group-row">
      <span class="foms-kmap-popup__group-main">
        <span class="foms-kmap-popup__status-dot" style="background:${statusColor(m)}"></span>
        <strong>#${m.id}</strong> ${m.customer_name || '-'}${when ? ` · ${when}` : ''}
      </span>
      <button type="button" class="btn btn-sm btn-outline-primary" data-order-id="${m.id}">상세</button>
    </div>`;
}

/** 주문이 모두 들어오는 범위. 모두 같은 자리면 null 이다. */
function boundsOf(orders: readonly MapOrder[]): LatLngBounds | null {
  const lats = orders.map((m) => m.latitude);
  const lngs = orders.map((m) => m.longitude);
  const [south, north] = [Math.min(...lats), Math.max(...lats)];
  const [west, east] = [Math.min(...lngs), Math.max(...lngs)];
  if (!(north - south > 1e-6 || east - west > 1e-6)) return null;
  const { LatLng, LatLngBounds } = kakaoMaps();
  return new LatLngBounds(new LatLng(south, west), new LatLng(north, east));
}

/** 묶인 핀이 펼쳐질 만큼 지도를 키운다. 자리가 서로 다르면 모두 보이는 범위로, 같으면 그 자리를 붙들고 키운다. */
function expandGroup(orders: readonly MapOrder[], position: LatLng, fitBounds: boolean): void {
  closePopup();
  try {
    const bounds = fitBounds ? boundsOf(orders) : null;
    if (bounds) {
      state.map?.setBounds(bounds, 60, 60, 60, 60);
      return;
    }
    state.map?.setLevel(DUPLICATE_EXPAND_MAX_LEVEL, { anchor: position });
    state.map?.panTo(position);
  } catch (e) { /* 지도를 못 움직여도 창은 닫혔다 */ }
}

interface GroupPopupOptions {
  title?: string;
  /** 주소가 서로 다른 주문을 묶은 창이면 켠다. */
  fitBounds?: boolean;
}

/** 접힌 핀을 눌렀을 때 그 안의 주문을 늘어놓는 창. 길 재기는 첫 주문의 자리로 한다. */
export function openGroupPopup(markersInGroup: readonly MapPin[], position: LatLng, { title, fitBounds = false }: GroupPopupOptions = {}): void {
  closePopup();
  const first = markersInGroup[0] as MapPin; // 묶음에는 늘 주문이 있다.
  const el = buildPopup({
    title: title || `같은 위치 ${markersInGroup.length}건`,
    body: html`
      <div class="foms-kmap-popup__group">
        ${fitBounds ? NOTHING : html`<div class="foms-kmap-popup__group-addr">${first.address || '-'}</div>`}
        ${markersInGroup.map(groupRow)}
      </div>`,
    routeOrder: first,
    mainButton: { name: 'foms-kmap-popup__expand', text: '펼쳐 보기', act: () => expandGroup(markersInGroup, position, fitBounds) },
  });
  el.querySelectorAll('button[data-order-id]').forEach((btn) => {
    btn.addEventListener('click', () => showDetail(btn.getAttribute('data-order-id') ?? ''));
  });
  mountPopup(el, position);
}
