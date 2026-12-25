/** 카카오 지도 띄우기와 핀 그리기. 화면은 여기서 내보내는 함수로만 지도를 다룬다. */
import { annotateDuplicates } from './marker-theme';
import { applyMarkerLayout } from './overlaps';
import { buildPill } from './pill';
import { closePopup } from './popup';
import { applyRouteCalcHighlight, resetRouteCalc } from './route-calc';
import { kakaoMaps } from './sdk';
import type { KakaoMap, LatLng, LatLngBounds } from './sdk';
import { DEFAULT_CENTER, SDK_FAILED, loadSdk, sdkReady, sdkState, state } from './state';
import type { MapOrder } from './state';

export interface MapOptions {
  /** 창에서 주문 상세를 누르면 할 일. 주지 않으면 전에 정한 것을 쓴다. */
  onOpenDetail?: ((orderId: number) => void) | null;
}

interface DrawOptions extends MapOptions {
  /** 보던 자리와 줌을 그대로 둔다. */
  preserveView?: boolean;
}

const distance = (a: LatLng, b: LatLng): number => (a.getLat() - b.getLat()) ** 2 + (a.getLng() - b.getLng()) ** 2;

/** 화면에 핀이 하나도 없으면 가운데에서 가장 가까운 핀의 자리. 하나라도 보이면 null. */
function nearestWhenNoneVisible(map: KakaoMap, isInside: (point: LatLng) => boolean): LatLng | null {
  const center = map.getCenter();
  const spots = state.markerItems
    .filter(function (item) { return item.overlay.getMap(); }) // 접혀서 숨은 핀은 뺀다
    .map(function (item) { return item.overlay.getPosition(); });
  const anyVisible = spots.some(isInside);
  let nearest: LatLng | null = null, nearestD = Infinity;
  if (!anyVisible) {
    spots.forEach(function (pos) {
      const d = distance(pos, center);
      if (d < nearestD) { nearestD = d; nearest = pos; }
    });
  }
  console.debug('[kmap] keepMarkersInView mapped=' + spots.length +
    ' anyVisible=' + anyVisible + ' panTo=' + !!nearest);
  return nearest;
}

/**
 * 확대하다 핀이 모두 화면 밖으로 나가면 가장 가까운 핀으로 지도를 민다. 핀이 다 사라진 것처럼 보이지 않게 한다.
 * 밀고 나면 핀이 보이므로 여러 번 불러도 한 번만 움직인다.
 */
function keepMarkersInView(): void {
  if (!state.map || !state.markerItems.length) return;
  try {
    const bounds = state.map.getBounds();
    const containFn = bounds.contain || bounds.contains;
    if (typeof containFn !== 'function') {
      console.debug('[kmap] bounds contain API 미탐지 — 팬 보정 생략');
      return;
    }
    const nearest = nearestWhenNoneVisible(state.map, function (pos) { return containFn.call(bounds, pos); });
    if (nearest) state.map.panTo(nearest);
  } catch (e) {
    // 카카오가 이벤트 안의 오류를 삼키므로 여기서 남겨야 알 수 있다.
    console.warn('[map-view-kakao] 팬 보정 실패', e);
  }
}

function clearOverlays(): void {
  closePopup();
  state.overlays.forEach(function (o) {
    try { o.setMap(null); } catch { /* 하나를 못 치워도 나머지는 치운다 */ }
  });
  state.overlays = [];
  state.markerItems = [];
}

/** 핀을 다시 그려도 고른 길은 남긴다. 고른 주문이 사라졌으면 푼다. */
function keepRouteCalc(markers: MapOrder[]): void {
  const { start, end } = state.routeCalc;
  if (!start) return;
  const liveIds = new Set(markers.map(function (m) { return String(m.id); }));
  if (!liveIds.has(String(start.id)) || (end && !liveIds.has(String(end.id)))) resetRouteCalc();
  else applyRouteCalcHighlight();
}

function drawMarkers(markers: MapOrder[]): { bounds: LatLngBounds; count: number } {
  const maps = kakaoMaps();
  clearOverlays();
  annotateDuplicates(markers);
  const bounds = new maps.LatLngBounds();
  markers.forEach(function (m) {
    const pos = new maps.LatLng(m.latitude, m.longitude);
    bounds.extend(pos);
    const pill = buildPill(m);
    const overlay = new maps.CustomOverlay({
      map: state.map, position: pos, content: pill,
      xAnchor: 0.5, yAnchor: 1, zIndex: 2
    });
    state.overlays.push(overlay);
    state.markerItems.push({ overlay: overlay, pill: pill, marker: m });
  });
  applyMarkerLayout();
  keepRouteCalc(markers);
  return { bounds: bounds, count: markers.length };
}

/** 지도를 지금 칸 크기에 맞추고, 마지막에 그린 핀이 모두 들어오게 한다. */
function fitAgain(map: KakaoMap, fitPins: boolean): void {
  try {
    map.relayout();
    if (fitPins && state.lastBounds && !state.lastBounds.isEmpty()) {
      map.setBounds(state.lastBounds, 40, 40, 40, 40);
    }
  } catch { /* 다음에 크기가 바뀔 때 다시 맞춘다 */ }
}

/** 지도 칸의 크기가 바뀌면 지도를 다시 맞춘다. 숨어 있다 처음 보일 때는 핀 범위까지 맞추지 않는다. */
function bindAutoRelayout(mapEl: HTMLElement, map: KakaoMap): void {
  if (typeof ResizeObserver !== 'function') return;
  let lastW = 0, lastH = 0;
  const ro = new ResizeObserver(function () {
    if (!mapEl.isConnected) { ro.disconnect(); return; }
    const w = mapEl.offsetWidth, h = mapEl.offsetHeight;
    if (w <= 0 || h <= 0 || (w === lastW && h === lastH)) return;
    const first = lastW === 0 && lastH === 0;
    lastW = w; lastH = h;
    fitAgain(map, !first);
  });
  ro.observe(mapEl);
}

function bindMapEvents(map: KakaoMap): void {
  const { event } = kakaoMaps();
  event.addListener(map, 'zoom_changed', function () {
    applyMarkerLayout();
  });
  // 움직임이 멎었다는 idle 이 오지 않을 때가 있어, 보이는 범위가 바뀐 뒤 잠시 기다렸다가도 본다.
  event.addListener(map, 'idle', function () {
    console.debug('[kmap] idle fired');
    keepMarkersInView();
  });
  let boundsDebounce: number | null = null;
  event.addListener(map, 'bounds_changed', function () {
    if (boundsDebounce) window.clearTimeout(boundsDebounce);
    boundsDebounce = window.setTimeout(keepMarkersInView, 250);
  });
}

/** 떠 있는 지도를 다시 쓰고, 없을 때만 새로 띄운다. 이벤트도 그때 한 번만 단다. */
function ensureMap(container: HTMLElement): KakaoMap {
  if (state.map && state.mapEl && state.mapEl.isConnected) return state.map;
  const maps = kakaoMaps();
  container.textContent = '';
  const mapEl = document.createElement('div');
  mapEl.className = 'foms-kmap-canvas';
  container.appendChild(mapEl);
  const map = new maps.Map(mapEl, {
    center: new maps.LatLng(DEFAULT_CENTER.lat, DEFAULT_CENTER.lng),
    level: 8
  });
  map.addControl(new maps.ZoomControl(), maps.ControlPosition.RIGHT);
  bindAutoRelayout(mapEl, map);
  bindMapEvents(map);
  state.map = map;
  state.mapEl = mapEl;
  return map;
}

function renderInto(container: HTMLElement, markers: MapOrder[], opts: DrawOptions): void {
  if (typeof opts.onOpenDetail === 'function') state.onOpenDetail = opts.onOpenDetail;
  const map = ensureMap(container);
  const result = drawMarkers(markers);
  if (result.count > 0) {
    state.lastBounds = result.bounds;
    if (!opts.preserveView) {
      try { map.relayout(); } catch { /* 크기를 못 맞춰도 핀 범위는 맞춘다 */ }
      map.setBounds(result.bounds, 40, 40, 40, 40);
    }
  }
  state.active = true;
}

/** 카카오 지도를 써 볼 수 있는지. 열쇠가 없거나 한 번 받지 못했으면 서버가 그린 지도를 쓴다. */
export function isUsable(container: HTMLElement | null): boolean {
  if (sdkState === SDK_FAILED) return false;
  return !!(container && container.getAttribute('data-kakao-js-key'));
}

/** 카카오 지도가 지금 떠 있는지. */
export function isActive(): boolean { return state.active && sdkState !== SDK_FAILED; }

/** 주문을 불러오는 동안 지도 도구를 먼저 받아 둔다. */
export function warm(key: string | null | undefined): void {
  if (!key) return;
  loadSdk(key, function () { /* 받아 두기만 한다. 그리는 일은 render 가 한다 */ });
}

/** 지도를 띄우고 핀을 그린다. false 를 받으면 부른 쪽이 서버가 그린 지도로 바꾼다. */
export function render(container: HTMLElement, markers: MapOrder[], opts: MapOptions = {}): Promise<boolean> {
  return new Promise(function (resolve) {
    const key = container.getAttribute('data-kakao-js-key') || '';
    loadSdk(key, function (ok) {
      if (!ok) { state.active = false; resolve(false); return; }
      try {
        renderInto(container, markers, opts);
        state.everRendered = true;
        resolve(true);
      } catch (e) {
        console.warn('[map-view-kakao] 렌더 실패', e);
        // 한 번이라도 떴으면 카카오 지도를 그대로 두고, 다음에 그릴 때 되살린다.
        if (!state.everRendered) state.active = false;
        resolve(state.everRendered);
      }
    });
  });
}

/** 보던 자리와 줌은 그대로 두고 핀만 다시 그린다. */
export function updateMarkers(container: HTMLElement, markers: MapOrder[], opts: MapOptions = {}): void {
  if (!isActive() || !sdkReady()) return;
  try {
    renderInto(container, markers, { ...opts, preserveView: true });
  } catch (e) {
    console.warn('[map-view-kakao] 마커 갱신 실패', e);
  }
}
