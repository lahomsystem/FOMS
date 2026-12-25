/** 겹친 핀을 펼치거나 묶어 보이기. 핀은 다시 만들지 않고 지도에 올리고 내리거나 자리만 옮긴다. */
import { kakaoMaps } from './sdk';
import { DUPLICATE_EXPAND_MAX_LEVEL, state } from './state';
import type { MapPin, MarkerItem } from './state';

type ScreenCluster = (typeof state.screenClusters)[number];

/** 같은 자리의 핀을 하나씩 펼쳐 보일 만큼 가까이 보고 있는지. */
export function isExpandedView(): boolean {
  if (!state.map || typeof state.map.getLevel !== 'function') return true;
  return state.map.getLevel() <= DUPLICATE_EXPAND_MAX_LEVEL;
}

/** 이 주문과 같은 자리에 있는 주문들. 자기도 들어 있다. */
export function groupMarkersOf(m: MapPin): MapPin[] {
  if (!m.__dupKey || m.__dupSize <= 1) return [m];
  return state.markerItems
    .filter(function (item) { return item.marker.__dupKey === m.__dupKey; })
    .map(function (item) { return item.marker; });
}

/** 핀을 모두 제자리에 다시 보이고, 같은 자리끼리 모아 준다. */
function restoreAndGroup(): Record<string, MarkerItem[]> {
  const groups: Record<string, MarkerItem[]> = {};
  state.markerItems.forEach(function (item) {
    item.pill.style.transform = '';
    item.overlay.setZIndex(2);
    if (!item.overlay.getMap()) item.overlay.setMap(state.map);
    const key = item.marker.__dupKey;
    if (key && item.marker.__dupSize > 1) (groups[key] = groups[key] || []).push(item);
  });
  return groups;
}

/** 첫 핀만 남긴다. 건수(xN)는 핀에 이미 적혀 있다. */
function foldGroup(items: MarkerItem[]): void {
  items.forEach(function (item, position) {
    if (position === 0) item.overlay.setZIndex(300 + items.length);
    else item.overlay.setMap(null);
  });
}

/** 가장 큰 핀에 맞춘 칸 사이. 아직 크기를 잴 수 없으면 보통 핀 크기로 친다. */
function groupSpacing(items: MarkerItem[]): { spacingX: number; spacingY: number } {
  let maxWidth = 0, maxHeight = 0;
  items.forEach(function (item) {
    const rect = item.pill.getBoundingClientRect();
    maxWidth = Math.max(maxWidth, rect.width || 0);
    maxHeight = Math.max(maxHeight, rect.height || 0);
  });
  return {
    spacingX: Math.min(240, Math.max(88, Math.round((maxWidth || 120) * 1.1))),
    spacingY: Math.max(52, Math.round((maxHeight || 36) * 1.35))
  };
}

/** 가운데에서 위로 쌓는 격자로 펼친다. 옆으로 갈수록 조금씩 올라간다. 서버가 그리는 지도와 같은 모양이다. */
function spreadGroup(items: MarkerItem[]): void {
  const columns = items.length <= 4 ? items.length : 3;
  const { spacingX, spacingY } = groupSpacing(items);
  items.forEach(function (item, position) {
    const row = Math.floor(position / columns);
    const rowStart = row * columns;
    const rowCount = Math.min(columns, items.length - rowStart);
    const column = position % columns;
    const rowCenter = (rowCount - 1) / 2;
    const dx = Math.round((column - rowCenter) * spacingX);
    const dy = -Math.round((row * spacingY) + (Math.abs(dx) * 0.16));
    item.pill.style.transform = 'translate(' + dx + 'px, ' + dy + 'px)';
    item.overlay.setZIndex(300 + position);
  });
}

function applyDuplicateLayout(): void {
  if (!state.map || !state.markerItems.length) return;
  const groups = restoreAndGroup();
  const expanded = isExpandedView();
  Object.values(groups).forEach(function (items) {
    if (items.length <= 1) return;
    items.sort(function (a, b) { return a.marker.__dupIndex - b.marker.__dupIndex; });
    if (expanded) spreadGroup(items);
    else foldGroup(items);
  });
}

// 멀리 볼 때는 주소가 달라도 화면에서 겹치는 핀을 하나로 묶는다. 화면을 핀 하나 크기의 칸으로 나눠 같은 칸끼리만 묶는다.
// 서로 닿은 핀을 이어 묶으면 빽빽한 곳에서 줄줄이 이어져 온 나라가 한 묶음이 된다.
const CLUSTER_CELL_W = 112;
const CLUSTER_CELL_H = 44;

function resetScreenClusters(): void {
  state.screenClusters = [];
  state.markerItems.forEach(function (item) {
    const badge = item.pill.querySelector('[data-cluster-badge]');
    if (badge) badge.remove();
    const dupBadge = item.pill.querySelector<HTMLElement>('.foms-kmap-pill__dup');
    if (dupBadge) dupBadge.style.display = '';
  });
}

/** 이 핀이 묶음의 대표면 그 묶음. */
export function findScreenCluster(marker: MapPin): ScreenCluster | null {
  return state.screenClusters.find(function (cluster) { return cluster.repMarker === marker; }) ?? null;
}

function setClusterBadge(item: MarkerItem, total: number): void {
  const dupBadge = item.pill.querySelector<HTMLElement>('.foms-kmap-pill__dup');
  if (dupBadge) dupBadge.style.display = 'none';
  const badge = document.createElement('span');
  badge.className = 'foms-kmap-pill__dup';
  badge.setAttribute('data-cluster-badge', '1');
  badge.textContent = 'x' + total;
  item.pill.appendChild(badge);
  item.pill.title = item.pill.title + ' · 주변 ' + total + '건';
}

/** 핀이 화면의 어느 칸에 있는지. 지도가 자리를 알려 주지 못하면 null. */
function screenCellOf(marker: MapPin, projection: ReturnType<NonNullable<typeof state.map>['getProjection']>): string | null {
  try {
    const pt = projection.containerPointFromCoords?.(new (kakaoMaps().LatLng)(marker.latitude, marker.longitude));
    return pt ? Math.floor(pt.x / CLUSTER_CELL_W) + ':' + Math.floor(pt.y / CLUSTER_CELL_H) : null;
  } catch { return null; }
}

/** 한 칸에 모인 핀을 주문 번호가 가장 큰 핀 하나로 묶는다. 줌이 바뀌어도 대표가 잘 바뀌지 않는다. */
function mergeCell(items: MarkerItem[]): void {
  items.sort(function (a, b) { return Number(b.marker.id) - Number(a.marker.id); });
  const [first, ...rest] = items;
  if (!first || !rest.length) return;
  const markers = [...new Set(items.flatMap(function (item) { return groupMarkersOf(item.marker); }))];
  first.overlay.setZIndex(400);
  rest.forEach(function (item) { item.overlay.setMap(null); });
  setClusterBadge(first, markers.length);
  state.screenClusters.push({ repMarker: first.marker, markers: markers });
}

function applyScreenClusters(): void {
  resetScreenClusters();
  if (!state.map || !state.markerItems.length) return;
  if (isExpandedView()) return;
  let projection: ReturnType<typeof state.map.getProjection>;
  try { projection = state.map.getProjection(); } catch { return; }
  if (!projection || typeof projection.containerPointFromCoords !== 'function') return;

  const cells: Record<string, MarkerItem[]> = {};
  state.markerItems.forEach(function (item) {
    if (!item.overlay.getMap()) return; // 같은 자리로 접혀 숨은 핀
    const key = screenCellOf(item.marker, projection);
    if (key) (cells[key] = cells[key] || []).push(item);
  });
  Object.values(cells).forEach(mergeCell);
}

/** 지금 줌에 맞게 핀을 접거나 펼친다. 지도를 밀기만 하면 핀끼리의 거리는 그대로라 부르지 않아도 된다. */
export function applyMarkerLayout(): void {
  applyDuplicateLayout();
  applyScreenClusters();
}
