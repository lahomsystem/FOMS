/** 두 곳 사이 거리와 시간 재기. */
import { reasonText } from '../../shell/api';
import type { Envelope } from '../../shell/api';
import { NOTHING, html, setHtml } from '../../shell/html';
import type { Html } from '../../shell/html';
import { kakaoMaps } from './sdk';
import type { LatLng } from './sdk';
import { state } from './state';
import type { MapOrder, RouteStop } from './state';

/** 서버가 잰 길. `route_coords` 는 [위도, 경도] 를 길 따라 늘어놓은 것이다. */
interface Route {
  distance_km?: number | null;
  duration_min?: number | null;
  toll?: number | null;
  route_coords?: [number, number][] | null;
  summary?: { distance_text?: string; duration_text?: string; toll_text?: string } | null;
}

/** 결과를 붙일 자리. 지도 요소 안이어야 왼쪽 위 구석에 놓인다. 그 바깥 칸은 자리를 잡는 기준이 아니라 화면 밖으로 나간다. */
function routeCalcContainer(): HTMLElement {
  return state.mapEl || document.getElementById('map-content') as HTMLElement;
}

function ensureRouteCalcPanel(): HTMLElement {
  if (state.routeCalc.panel && state.routeCalc.panel.isConnected) return state.routeCalc.panel;
  const panel = document.createElement('div');
  panel.className = 'foms-kmap-routecalc';
  routeCalcContainer().appendChild(panel);
  state.routeCalc.panel = panel;
  return panel;
}

function setRouteCalcPanel(body: Html, withReset: boolean): void {
  const panel = ensureRouteCalcPanel();
  setHtml(panel, html`
    <div class="foms-kmap-routecalc__head">🚗 경로 계산</div>${body}
    ${withReset ? html`<button type="button" class="btn btn-sm btn-secondary foms-kmap-routecalc__reset">초기화</button>` : NOTHING}`);
  const reset = panel.querySelector('.foms-kmap-routecalc__reset');
  if (reset) reset.addEventListener('click', resetRouteCalc);
}

/** 출발 · 도착으로 고른 핀을 눈에 띄게 한다. 핀을 다시 그린 뒤에도 부른다. */
export function applyRouteCalcHighlight(): void {
  state.markerItems.forEach(function (item) {
    const id = String(item.marker.id);
    item.pill.classList.toggle('foms-kmap-pill--route-start',
      !!(state.routeCalc.start && String(state.routeCalc.start.id) === id));
    item.pill.classList.toggle('foms-kmap-pill--route-end',
      !!(state.routeCalc.end && String(state.routeCalc.end.id) === id));
  });
}

export function resetRouteCalc(): void {
  state.routeCalc.start = null;
  state.routeCalc.end = null;
  if (state.routeCalc.line) {
    try { state.routeCalc.line.setMap(null); } catch (e) { /* 선을 못 지워도 고른 것은 비운다 */ }
    state.routeCalc.line = null;
  }
  if (state.routeCalc.panel) {
    state.routeCalc.panel.remove();
    state.routeCalc.panel = null;
  }
  applyRouteCalcHighlight();
}

/** 창의 길 재기 단추에 적을 글. 출발을 골랐으면 도착을 고르게 하고, 다 골랐으면 처음으로 돌아간다. */
export function routeCalcBtnLabel(m: MapOrder): string {
  if (state.routeCalc.start && !state.routeCalc.end) {
    return String(state.routeCalc.start.id) === String(m.id) ? '출발 해제' : '도착 지정';
  }
  return '경로 시작';
}

/** 첫 번째로 누른 주문은 출발, 두 번째는 도착이 된다. 결과가 나온 뒤에 또 누르면 그 주문이 새 출발이다. */
export function onRouteCalcAction(m: MapOrder): void {
  if (state.routeCalc.start && state.routeCalc.end) resetRouteCalc();
  else if (state.routeCalc.start && String(state.routeCalc.start.id) === String(m.id)) {
    resetRouteCalc();
    return;
  }
  const sel = { id: m.id, name: m.customer_name || '-', lat: m.latitude, lng: m.longitude };
  if (!state.routeCalc.start) {
    state.routeCalc.start = sel;
    applyRouteCalcHighlight();
    setRouteCalcPanel(html`
      <div><strong>출발:</strong> ${sel.name}</div>
      <div class="foms-kmap-routecalc__hint">도착 주문의 팝업에서 '도착 지정'을 눌러주세요.</div>`, true);
    return;
  }
  state.routeCalc.end = sel;
  applyRouteCalcHighlight();
  void runRouteCalc(state.routeCalc.start, sel);
}

function showRouteError(reason: string): void {
  setRouteCalcPanel(html`<div class="foms-kmap-routecalc__error">오류: ${reason}</div>`, true);
}

async function runRouteCalc(start: RouteStop, end: RouteStop): Promise<void> {
  setRouteCalcPanel(html`<div>경로 계산 중... 잠시만 기다려주세요.</div>`, false);
  const qs = 'start_lat=' + encodeURIComponent(start.lat) + '&start_lng=' + encodeURIComponent(start.lng) +
    '&end_lat=' + encodeURIComponent(end.lat) + '&end_lng=' + encodeURIComponent(end.lng);
  try {
    const answer = await (await fetch('/api/calculate_route?' + qs)).json() as Envelope<Route> | null;
    if (answer?.success && answer.data) {
      showRoute(answer.data, start, end);
      return;
    }
    console.warn('[map-view-kakao] 경로 계산 실패', answer?.error);
    showRouteError(reasonText(answer?.error) || '경로를 계산할 수 없습니다.');
  } catch (err) {
    console.warn('[map-view-kakao] 경로 계산 오류', err);
    showRouteError('경로 계산에 실패했습니다.');
  }
}

function showRoute(route: Route, start: RouteStop, end: RouteStop): void {
  const road = roadPath(route);
  drawRouteLine(road ?? [pointOf(start), pointOf(end)], road !== null);
  fitRoute(start, end);
  setRouteCalcPanel(routeResult(route, start, end, road !== null), true);
}

function pointOf(stop: RouteStop): LatLng {
  return new (kakaoMaps().LatLng)(stop.lat, stop.lng);
}

/** 실제 길. 서버가 길을 주지 않았으면 null 이다. */
function roadPath({ route_coords: coords }: Route): LatLng[] | null {
  if (!Array.isArray(coords) || coords.length <= 1) return null;
  const { LatLng } = kakaoMaps();
  return coords.map(([lat, lng]) => new LatLng(lat, lng));
}

/** 앞서 그린 선을 지우고 새로 긋는다. 실제 길이 아닌 직선은 점선으로 흐리게 긋는다. */
function drawRouteLine(path: LatLng[], isRoad: boolean): void {
  const { Polyline } = kakaoMaps();
  if (state.routeCalc.line) {
    try { state.routeCalc.line.setMap(null); } catch (e) { /* 옛 선을 못 지워도 새 선은 긋는다 */ }
  }
  state.routeCalc.line = new Polyline({
    map: state.map, path, strokeWeight: 5,
    strokeColor: '#ff4757',
    strokeOpacity: isRoad ? 0.8 : 0.6,
    strokeStyle: isRoad ? 'solid' : 'shortdash'
  });
}

function fitRoute(start: RouteStop, end: RouteStop): void {
  const bounds = new (kakaoMaps().LatLngBounds)();
  bounds.extend(pointOf(start));
  bounds.extend(pointOf(end));
  try { state.map?.setBounds(bounds, 50, 50, 50, 50); } catch (e) { /* 화면을 못 맞춰도 결과는 보인다 */ }
}

function routeResult(route: Route, start: RouteStop, end: RouteStop, isRoad: boolean): Html {
  const summary = route.summary || {};
  return html`
    <div><strong>출발:</strong> ${start.name}</div>
    <div><strong>도착:</strong> ${end.name}</div>
    <div><strong>거리:</strong> ${summary.distance_text || (route.distance_km ?? '-') + 'km'}</div>
    <div><strong>소요시간:</strong> ${summary.duration_text || (route.duration_min ?? '-') + '분'}</div>
    <div><strong>통행료:</strong> ${summary.toll_text || (route.toll || 0) + '원'}</div>
    ${isRoad ? NOTHING : html`<div class="foms-kmap-routecalc__hint">실도로 경로 정보가 없어 직선(점선)으로 표시했습니다.</div>`}`;
}
