/** 카카오 지도가 함께 쓰는 값과 지도 도구 싣기. */
import type { KakaoMap, LatLngBounds, MapLine, MapOverlay } from './sdk';

/** 서버가 지도에 찍으라고 준 주문 하나. `as_` 로 시작하는 칸은 AS 지도에만 있다. */
export interface MapOrder {
  id: number;
  latitude: number;
  longitude: number;
  customer_name?: string | null;
  phone?: string | null;
  address?: string | null;
  product?: string | null;
  status?: string | null;
  received_date?: string | null;
  measurement_time?: string | null;
  manager_name?: string | null;
  manager_bg_color?: string | null;
  manager_bg_source?: string | null;
  manager_text_color?: string | null;
  duplicate_location_group_key?: string | null;
  duplicate_address_group_key?: string | null;
  duplicate_group_key?: string | null;
  /** 출고 지도의 핀 번호와, 번호를 뺀 이름. */
  pin_prefix?: string | null;
  pin_name?: string | null;
  as_availability?: { days?: string | null } | null;
  as_availability_label?: string | null;
  as_bucket?: string | null;
  as_bucket_label?: string | null;
  as_visit_date?: string | null;
  /** 방문일까지 남은 날. 지났으면 0 보다 작다. */
  as_visit_dday?: number | null;
  as_content_preview?: string | null;
  as_recent_log_preview?: string | null;
  as_billing_text?: string | null;
  as_received_date?: string | null;
}

/** 같은 자리에 겹친 주문을 세어 둔 것. `annotateDuplicates` 가 채운다. */
export interface MapPin extends MapOrder {
  __dupKey: string | null;
  __dupSize: number;
  __dupIndex: number;
}

export interface MarkerItem {
  overlay: MapOverlay;
  pill: HTMLElement;
  marker: MapPin;
}

export interface RouteStop {
  id: number;
  name: string;
  lat: number;
  lng: number;
}

interface MapState {
  map: KakaoMap | null;
  mapEl: HTMLElement | null;
  /** 지울 때 한꺼번에 치울 핀. */
  overlays: MapOverlay[];
  markerItems: MarkerItem[];
  popup: MapOverlay | null;
  active: boolean;
  /** 이 화면에서 카카오 지도가 한 번이라도 떴는지. 떴으면 서버가 그린 지도로 바꾸지 않는다. */
  everRendered: boolean;
  /** 지도를 그리라고 한 쪽이 정한, 주문 상세를 여는 법. */
  onOpenDetail: ((orderId: number) => void) | null;
  /** 위가 비었을 때 주문 상세를 여는 법. 화면을 시작할 때 채운다. */
  openDetail?: (orderId: number) => void;
  /** 화면에서 서로 겹쳐 하나로 묶은 핀들. */
  screenClusters: { repMarker: MapPin; markers: MapPin[] }[];
  /** 주문 두 곳 사이 길 재기. 핀을 다시 그려도 선과 결과는 남는다. */
  routeCalc: { start: RouteStop | null; end: RouteStop | null; line: MapLine | null; panel: HTMLElement | null };
  /** 마지막으로 그린 핀이 모두 들어오는 범위. */
  lastBounds?: LatLngBounds;
}

// 상태 색 · 겹친 핀 색 · 이름 길이 · 처음 중심은 서버가 그리는 지도(map_generator · geocode_config)와 같아야 한다.
export const STATUS_COLORS: Record<string, string> = {
  RECEIVED: '#007bff', MEASURE: '#28a745', MEASURED: '#28a745',
  DRAWING: '#6f42c1', CONFIRM: '#0d6efd', PRODUCTION: '#fd7e14',
  CONSTRUCTION: '#20c997', CS: '#dc3545', CONFIRMED: '#28a745',
  IN_PRODUCTION: '#ffc107', COMPLETED: '#6c757d', SHIPPED: '#17a2b8',
  DELIVERED: '#20c997', CANCELLED: '#dc3545', ON_HOLD: '#fd7e14',
  AS_RECEIVED: '#dc3545', AS: '#fd7e14', AS_COMPLETED: '#6c757d'
};
export const STATUS_FALLBACK_COLOR = '#6c757d';
export const OVERLAP_COLOR = '#f8c8d8';
export const NAME_MAX_LEN = 8;
// 찍을 핀이 없을 때 보이는 자리.
export const DEFAULT_CENTER = { lat: 37.5665, lng: 126.9780 };
// 카카오는 숫자가 작을수록 크게 보인다. 이 값까지는 같은 자리의 핀을 하나씩 펼치고, 더 멀어지면 대표 하나와 xN 으로 접는다.
export const DUPLICATE_EXPAND_MAX_LEVEL = 5;
// 쌓는 차례: 핀 2 < 같은 자리 대표 300대 < 화면에서 겹친 묶음의 대표 400 < 창.
export const POPUP_ZINDEX = 500;

const SDK_IDLE = 0;
const SDK_LOADING = 1;
const SDK_READY = 2;
export const SDK_FAILED = 3;
export let sdkState = SDK_IDLE;
const sdkWaiters: ((ok: boolean) => void)[] = [];

// 한 화면에 지도는 하나다.
export const state: MapState = {
  map: null,
  mapEl: null,
  overlays: [],
  markerItems: [],
  popup: null,
  active: false,
  everRendered: false,
  onOpenDetail: null,
  screenClusters: [],
  routeCalc: { start: null, end: null, line: null, panel: null }
};

// 휴대폰으로 보는 조건. foms-shell.css · map-mobile.css 와 글자까지 같아야 한다.
const MOBILE_GATE = '(max-width: 991.98px), ((min-width: 992px) and (pointer: coarse) and (orientation: portrait))';

export function escapeHtml(value: unknown): string {
  return String(value == null ? '' : value)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

export function isMobileView(): boolean {
  return !!(window.matchMedia && window.matchMedia(MOBILE_GATE).matches);
}

export function openOrderDetailFromPopup(orderId: number | string): void {
  const open = state.onOpenDetail ?? state.openDetail;
  open?.(Number(orderId));
}

export function sdkReady(): boolean {
  return !!(window.kakao && window.kakao.maps && window.kakao.maps.Map);
}

function flushSdkWaiters(ok: boolean): void {
  const list = sdkWaiters.slice();
  sdkWaiters.length = 0;
  for (const waiter of list) {
    try { waiter(ok); } catch { /* 하나가 실패해도 나머지에는 알린다 */ }
  }
}

/** 지도 도구를 한 번만 받고, 쓸 수 있는지를 알려 준다. 받는 중에 또 부르면 함께 기다린다. */
export function loadSdk(jsKey: string, cb: (ok: boolean) => void): void {
  if (sdkReady()) { cb(true); return; }
  if (sdkState === SDK_FAILED) { cb(false); return; }
  sdkWaiters.push(cb);
  if (sdkState === SDK_LOADING) return;
  // 화면 머리에서 이미 받는 중이면 그것을 기다린다. 또 받으면 도구가 두 번 돈다.
  const earlySdk = window.__FOMS_KAKAO_SDK;
  if (earlySdk && typeof earlySdk.then === 'function') {
    sdkState = SDK_LOADING;
    earlySdk.then(function (ok) {
      sdkState = (ok && sdkReady()) ? SDK_READY : SDK_FAILED;
      flushSdkWaiters(sdkState === SDK_READY);
    });
    return;
  }
  if (!jsKey) { sdkState = SDK_FAILED; flushSdkWaiters(false); return; }
  sdkState = SDK_LOADING;
  const s = document.createElement('script');
  s.id = 'foms-kakao-maps-sdk';
  s.async = true;
  s.src = 'https://dapi.kakao.com/v2/maps/sdk.js?appkey=' +
    encodeURIComponent(jsKey) + '&autoload=false';
  s.onload = function () {
    if (!window.kakao || !window.kakao.maps || !window.kakao.maps.load) {
      sdkState = SDK_FAILED; flushSdkWaiters(false); return;
    }
    window.kakao.maps.load(function () {
      sdkState = sdkReady() ? SDK_READY : SDK_FAILED;
      flushSdkWaiters(sdkState === SDK_READY);
    });
  };
  s.onerror = function () { sdkState = SDK_FAILED; flushSdkWaiters(false); };
  document.head.appendChild(s);
}
