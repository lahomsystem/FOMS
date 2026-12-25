/** 가까운 일정을 찾아 그린다. */
import { html, setHtml } from '../shell/html';

import { hasCandidates, lightTab, listFor, listsOf, noCandidates, type NearbyAnswer } from './candidates';
import { closestOf } from './listen';
import { renderResults } from './search-results';

/** 찾기 창을 연 AS 건. 주소를 고쳐 다시 찾을 때와 일정에 이을 때 쓴다. */
export const searching = { orderId: '', linkedRefId: '' };

/** 찾은 주소의 자리. 지도에서 떠나는 곳이 된다. */
export let refPoint: { lat: number; lng: number; address: string } | null = null;

let lists = noCandidates();

const LOADING = html`
  <div class="text-center py-4">
    <div class="spinner-border text-primary" role="status"></div>
    <div class="mt-2 text-muted small">주변 일정을 검색 중입니다...</div>
  </div>`;
const NOTHING_NEAR = html`
  <div class="text-center py-5 text-muted">
    <i class="fas fa-calendar-times mb-2" style="font-size:2rem;"></i>
    <p>30km 반경 내에 예정된 출고/시공 일정이 없습니다.</p>
  </div>`;
const FAILED = html`<div class="text-center py-3 text-danger">오류가 발생했습니다.</div>`;

const byId = (id: string) => document.getElementById(id);

function showIn(id: string, display: string): void {
  const element = byId(id);
  if (element) element.style.display = display;
}

function show(sort: string): void {
  renderResults(listFor(lists, sort), sort, Boolean(searching.orderId), searching.linkedRefId);
}

function clearScreen(list: Element | null): void {
  const tabs = byId('scheduleSortTabs');
  if (tabs) lightTab(tabs, tabs.querySelector('.nav-link'));
  ['scheduleSortTabs', 'scheduleSearchRadiusBadge', 'scheduleMapLink', 'scheduleSearchFallbackAlert']
    .forEach((id) => showIn(id, 'none'));
  if (list) setHtml(list, LOADING);
  refPoint = null;
}

async function fetchNearby(address: string, lat?: string, lng?: string): Promise<NearbyAnswer> {
  const params = new URLSearchParams({ address });
  if (searching.orderId) params.append('exclude_id', searching.orderId);
  if (lat && lng) {
    params.append('lat', lat);
    params.append('lng', lng);
  }
  const res = await fetch(`/api/orders/nearby?${params.toString()}`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json() as NearbyAnswer;
}

function rememberPoint(address: string, { ref_lat: lat, ref_lng: lng }: NearbyAnswer): void {
  if (typeof lat === 'number' && Number.isFinite(lat) && typeof lng === 'number' && Number.isFinite(lng)) {
    refPoint = { lat, lng, address };
  }
}

/** 찾은 반경과 카카오맵 가는 길을 보여 준다. 주소의 자리를 못 찾아 반경이 없으면 경고를 보여 준다. */
function showAround(address: string, data: NearbyAnswer): void {
  showIn('scheduleSearchFallbackAlert', data.search_radius_km ? 'none' : '');
  const radius = byId('scheduleSearchRadiusText');
  if (radius && data.search_radius_km) {
    radius.textContent = `반경 ${data.search_radius_km}km 내 검색 결과`;
    showIn('scheduleSearchRadiusBadge', 'block');
  }
  const link = byId('scheduleMapLink') as HTMLAnchorElement | null;
  if (link) {
    const place = encodeURIComponent(address);
    link.href = data.ref_lat && data.ref_lng
      ? `https://map.kakao.com/link/to/${place},${data.ref_lat},${data.ref_lng}`
      : `https://map.kakao.com/?q=${place}`;
    link.style.display = '';
  }
  showIn('scheduleSortTabs', '');
}

/** 주소 가까이의 일정을 찾아 가까운 차례로 보여 준다. */
export async function runSearch(address: string, lat?: string, lng?: string): Promise<void> {
  const list = byId('scheduleSearchResults');
  clearScreen(list);
  try {
    const data = await fetchNearby(address, lat, lng);
    const found = listsOf(data);
    if (!data.success || !hasCandidates(found)) {
      if (list) setHtml(list, NOTHING_NEAR);
      return;
    }
    lists = found;
    rememberPoint(address, data);
    showAround(address, data);
    show('distance');
  } catch (error) {
    console.error(error);
    if (list) setHtml(list, FAILED);
  }
}

export function onSortClick(e: MouseEvent): void {
  const tab = closestOf(e, '[data-sort]');
  if (!tab) return;
  lightTab(e.currentTarget as Element, tab);
  show(tab.dataset.sort ?? '');
}
