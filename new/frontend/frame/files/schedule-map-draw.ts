/** 지도에 두 지점과 길을 그린다. */
import { loadedMaps, type Bounds, type KakaoMap } from './schedule-map-kakao';

export interface Spot {
  lat: number;
  lng: number;
  address: string;
  name?: string;
}

/** 창을 연 차례 번호와 지금 그려진 지도. 늦게 온 답을 버리는 데 쓴다. */
export const shown: { turn: number; map: KakaoMap | null } = { turn: 0, map: null };

function shorten(address: string, most: number): string {
  const text = String(address || '').trim();
  return text.length <= most ? text : `${text.slice(0, most)}…`;
}

// 카카오 기본 마커는 색을 나눌 수 없어 글자 표를 올린다.
function addPin(map: KakaoMap, spot: Spot, modifier: string, label: string, title: string): void {
  const maps = loadedMaps();
  const pin = document.createElement('span');
  pin.className = `schedule-map-pin ${modifier}`;
  pin.textContent = label;
  pin.title = title || '';
  new maps.CustomOverlay({ map, position: new maps.LatLng(spot.lat, spot.lng), content: pin, yAnchor: 1.2 });
}

function fit(map: KakaoMap, bounds: Bounds): void {
  try {
    map.setBounds(bounds, 40, 40, 40, 40);
  } catch {
    return; // 맞추지 못하면 지금 보이는 자리를 그대로 둔다.
  }
}

function relayout(map: KakaoMap): void {
  try {
    map.relayout();
  } catch {
    return; // 다시 재지 못해도 지도는 보인다.
  }
}

export function drawSpots(container: Element, from: Spot, to: Spot): KakaoMap {
  const maps = loadedMaps();
  const map = new maps.Map(container, { center: new maps.LatLng(from.lat, from.lng), level: 8 });
  shown.map = map;
  addPin(map, from, 'schedule-map-pin--from', '기준', shorten(from.address, 80));
  addPin(map, to, 'schedule-map-pin--to', to.name || '시공지', to.address);
  const bounds = new maps.LatLngBounds();
  bounds.extend(new maps.LatLng(from.lat, from.lng));
  bounds.extend(new maps.LatLng(to.lat, to.lng));
  fit(map, bounds);
  // 창이 뜬 바로 뒤에는 지도 칸 크기가 늦게 정해져 한 번 더 맞춘다.
  requestAnimationFrame(() => {
    if (shown.map !== map) return;
    relayout(map);
    fit(map, bounds);
  });
  return map;
}

export function drawRoute(map: KakaoMap, coords: [number, number][]): void {
  const maps = loadedMaps();
  const path = coords.map((point) => new maps.LatLng(point[0], point[1]));
  new maps.Polyline({ map, path, strokeWeight: 5, strokeColor: '#ff4757', strokeOpacity: 0.8 });
  const bounds = new maps.LatLngBounds();
  path.forEach((point) => bounds.extend(point));
  fit(map, bounds);
}
