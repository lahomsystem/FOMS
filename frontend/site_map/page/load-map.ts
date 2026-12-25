/** 주문을 받아 지도와 목록을 그린다. 카카오 지도가 안 되면 서버가 만든 지도를 쓴다. */
import { reasonText } from '../../shell/api';
import { Html, setHtml } from '../../shell/html';
import { isActive, isUsable, render, updateMarkers } from '../kakao/map';
import type { MapOrder } from '../kakao/state';
import {
  applyMapCommonParams,
  applyShipMarks,
  asDetailHandler,
  dashboardParam,
  initialMine,
  isAsMap,
  isShipMap,
  readFilters,
  updateHeaderTitle,
} from './filters';
import type { Filters } from './filters';
import { applyOrdersAndPoll, clearGeocodePoll, continueGeocodePoll, isPending } from './geocode-poll';
import { hideLoading, part, showError, showLoading, updateAvailUnknownNote, updateTruncateNotice } from './notices';
import type { MapSummary } from './notices';
import { updateOrderList } from './order-list';
import { currentOrders, setCurrentOrders } from './state';
import type { ListOrder } from './state';

/** 목록과 핀. `data` 는 지도에 찍을 핀이고 `orders` 는 좌표가 없는 것까지 담은 목록이다. */
interface MapAnswer {
  success: boolean;
  error?: string | null;
  data?: MapOrder[] | null;
  orders?: ListOrder[] | null;
  summary?: MapSummary | null;
}

/** 서버가 HTML 로 만들어 준 지도. */
interface DrawnMap {
  success: boolean;
  error?: string | null;
  map_html: string;
  orders?: ListOrder[] | null;
  limit_truncated?: boolean;
  snapshot?: { summary?: MapSummary | null } | null;
}

/** 화면 맨 위의 짧은 스크립트가 미리 보내 둔 첫 요청. */
interface EarlyRequest {
  url: string;
  promise: Promise<MapAnswer>;
  used: boolean;
}

const page: Window & { __FOMS_MAP_EARLY?: EarlyRequest } = window;

const fetchJson = async <T>(url: string): Promise<T> => (await fetch(url)).json() as Promise<T>;

/** 서버가 만든 지도에서 우리 화면에 필요 없는 색 설명 상자와 작은 지도를 뺀다. */
function cleanupMapOverlays(): void {
  const doc = document.querySelector<HTMLIFrameElement>('#map-content iframe')?.contentDocument;
  if (!doc) return;
  for (const box of doc.querySelectorAll('div')) {
    const style = (box.getAttribute('style') || '').toLowerCase();
    if (['position: fixed', 'bottom: 50px', 'left: 50px'].every((rule) => style.includes(rule))) box.remove();
  }
  doc.querySelectorAll('.leaflet-control-minimap').forEach((box) => box.remove());
}

/** 지도를 새로 부른다. `isAutoPoll` 이면 지도는 그대로 두고 목록과 핀만 다시 받는다. */
export function loadMap(isAutoPoll?: boolean): void {
  if (!isAutoPoll) {
    clearGeocodePoll();
    showLoading();
  }
  const filters = readFilters();
  updateHeaderTitle(filters);
  if (isAutoPoll) void refreshOrders(filters);
  else if (isUsable(part('map-content'))) void loadMapKakao(filters);
  else void loadMapFolium(filters);
}

function addSearch(params: URLSearchParams, { search }: Filters): void {
  if (search) params.set('q', search);
  if (dashboardParam) params.set('dashboard', dashboardParam);
  if (initialMine) params.set('mine', initialMine);
}

/** 값을 넣는 차례를 바꾸지 않는다. 화면 맨 위의 스크립트가 미리 보낸 주소와 글자까지 같아야 그 답을 쓴다. */
function mapDataUrl(filters: Filters, first: Record<string, string> = {}): string {
  const params = new URLSearchParams(first);
  applyMapCommonParams(params, filters.date, filters.status);
  if (filters.manager) params.set('manager', filters.manager);
  addSearch(params, filters);
  applyShipMarks(params, filters.date);
  return `/api/map_data?${params}`;
}

/** 목록 없이 핀만 왔을 때, 기다리던 주문에 새 좌표를 채운다. 채운 것이 있으면 참이다. */
function fillCoordinates(pins: readonly MapOrder[]): boolean {
  const found = new Map(pins.map((pin) => [pin.id, pin]));
  let anyResolved = false;
  setCurrentOrders(currentOrders.map((order) => {
    const pin = found.get(order.id);
    if (!pin || !isPending(order)) return order;
    anyResolved = true;
    return { ...order, conversion_status: 'success', latitude: pin.latitude, longitude: pin.longitude };
  }));
  if (anyResolved) updateOrderList(currentOrders);
  return anyResolved;
}

/** 받은 목록으로 바꾼다. 기다리던 주문 가운데 좌표를 찾은 것이 있으면 참이다. */
function takeOrders(orders: ListOrder[], waiting: ReadonlySet<number>): boolean {
  setCurrentOrders(orders);
  updateOrderList(currentOrders);
  return orders.some((order) => waiting.has(order.id) && order.conversion_status === 'success');
}

async function refreshOrders(filters: Filters): Promise<void> {
  const waiting = new Set(currentOrders.filter(isPending).map((order) => order.id));
  try {
    const answer = await fetchJson<MapAnswer>(mapDataUrl(filters));
    if (!answer.success) {
      clearGeocodePoll();
      return;
    }
    // 카카오 지도는 보던 자리를 그대로 두고 핀만 바꾼다. 서버가 만든 지도는 핀만 바꿀 수 없어 통째로 다시 부른다.
    const kakaoActive = isActive();
    const listed = Array.isArray(answer.orders);
    const resolved = answer.orders && listed ? takeOrders(answer.orders, waiting) : fillCoordinates(answer.data || []);
    if (listed && resolved && !kakaoActive) {
      loadMap();
      return;
    }
    part('order-count-badge').textContent = String(currentOrders.length);
    if (kakaoActive) updateMarkers(part('map-content'), answer.data || [], { onOpenDetail: asDetailHandler });
    continueGeocodePoll(resolved);
  } catch {
    clearGeocodePoll();
  }
}

function showFailure(message: string): void {
  clearGeocodePoll();
  showError(message);
  setCurrentOrders([]);
  updateOrderList([]);
}

function showLoadError(label: string, error: unknown): void {
  console.error(label, error);
  showFailure('서버 연결 오류가 발생했습니다.');
}

function showAsNotices(truncated: MapSummary | null | undefined, summary: MapSummary | null | undefined): void {
  if (!isAsMap) return;
  updateTruncateNotice(truncated);
  updateAvailUnknownNote(summary);
}

/** 미리 보낸 요청이 지금 보낼 것과 같으면 한 번만 그 답을 쓴다. */
function askMapData(url: string): Promise<MapAnswer> {
  const early = page.__FOMS_MAP_EARLY;
  if (!early || early.used || early.url !== url) return fetchJson<MapAnswer>(url);
  early.used = true;
  return early.promise;
}

async function drawKakao(answer: MapAnswer, filters: Filters): Promise<void> {
  const drawn = await render(part('map-content'), answer.data || [], { onOpenDetail: asDetailHandler });
  if (drawn) {
    applyOrdersAndPoll(answer.orders);
    return;
  }
  console.warn('카카오 지도를 쓸 수 없어 서버가 만든 지도를 부릅니다.');
  showLoading();
  await loadMapFolium(filters);
}

async function loadMapKakao(filters: Filters): Promise<void> {
  try {
    const answer = await askMapData(mapDataUrl(filters, { enqueue: '1' }));
    if (!answer.success) {
      showFailure(reasonText(answer.error) || '지도를 로드할 수 없습니다.');
      return;
    }
    // 숨은 칸에 지도를 만들면 크기가 0 이 되어 빈 지도가 나오므로, 그리기 전에 칸부터 보인다.
    hideLoading();
    showAsNotices(answer.summary, answer.summary);
    void drawKakao(answer, filters);
  } catch (error) {
    showLoadError('지도 데이터 로드 오류:', error);
  }
}

async function loadMapFolium(filters: Filters): Promise<void> {
  const params = new URLSearchParams({
    manager: filters.manager,
    title: isAsMap ? 'AS 미완료 지도' : `${filters.date} 주문 지도`,
  });
  applyMapCommonParams(params, filters.date, filters.status);
  addSearch(params, filters);
  try {
    const answer = await fetchJson<DrawnMap>(`/api/generate_map?${params}`);
    if (!answer.success) {
      showFailure(reasonText(answer.error) || '지도를 로드할 수 없습니다.');
      return;
    }
    setHtml(part('map-content'), new Html(answer.map_html));
    hideLoading();
    // 지도는 틀 안에서 늦게 그려지므로 두 번 치운다.
    setTimeout(cleanupMapOverlays, 200);
    setTimeout(cleanupMapOverlays, 800);
    showAsNotices({ limit_truncated: answer.limit_truncated ?? false }, answer.snapshot?.summary);
    applyOrdersAndPoll(answer.orders);
  } catch (error) {
    showLoadError('지도 로드 오류:', error);
  }
}

/** 새 창으로 열었으면 창을 닫고, 아니면 지도를 연 화면으로 돌아간다. */
export function closeMap(): void {
  if (window.opener) {
    window.close();
    return;
  }
  const date = new URLSearchParams(window.location.search).get('date');
  if (isAsMap) window.location.href = '/erp/as?tab=incomplete';
  else if (date && isShipMap) window.location.href = `/erp/shipment?date=${encodeURIComponent(date)}`;
  else if (date) window.location.href = `/erp/measurement?date=${date}`;
  else if (window.history.length > 1) window.history.back();
  else window.location.href = '/';
}
