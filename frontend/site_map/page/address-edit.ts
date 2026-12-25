/** 주소를 찾아 바꾸고 지도를 다시 그린다. */
import type { Envelope } from '../../shell/api';
import { html, setHtml, NOTHING } from '../../shell/html';
import { hideModal, showModal } from '../../shell/shared-scripts';
import { loadMap } from './load-map';
import { serverErrorText } from './manager-edit';
import { updateOrderList } from './order-list';
import { currentOrders, type ListOrder } from './state';

/** 주소 검색이 돌려주는 자리 하나. */
interface Place {
  road_address_name?: string | null;
  address_name?: string | null;
  building_name?: string | null;
  region_3depth_name?: string | null;
}

/** 주소를 저장한 답. 내용이 `data` 가 아니라 답의 바깥 칸에 있다. */
interface Saved extends Envelope<unknown> {
  conversion_status?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  geocode_queued?: boolean;
}

/** 검색 결과에서 고른 주소. 고르지 않았으면 빈 글이다. */
let selectedModalAddress = '';

function byId<T extends HTMLElement = HTMLElement>(id: string): T {
  return document.getElementById(id) as T;
}

const queryBox = (): HTMLInputElement => byId<HTMLInputElement>('map-address-query');

function showStatus(text: string): void {
  byId('map-address-status').textContent = text;
}

function findOrder(orderId: number): ListOrder | undefined {
  return currentOrders.find((order) => order.id === orderId);
}

/** 지금 주소를 보인다. 좌표로 바꾸지 못한 주소는 빨간 칸에 적는다. */
function showCurrentAddress(order: ListOrder | undefined): void {
  const isGeocodeFailure = order?.conversion_status === 'failed' || order?.conversion_status === 'pending';
  byId('map-address-error-alert').style.display = isGeocodeFailure ? 'flex' : 'none';
  byId('map-address-normal-alert').style.display = isGeocodeFailure ? 'none' : 'flex';
  byId(isGeocodeFailure ? 'map-address-current' : 'map-address-current-normal').textContent = order?.address || '(주소 없음)';
}

/** 주소 창을 열고, 지금 주소로 곧바로 찾아 본다. */
export function openAddressEdit(orderId: number): void {
  const modal = document.getElementById('mapAddressSearchModal');
  if (!modal) return;
  const order = findOrder(orderId);
  const address = order?.address || '';

  selectedModalAddress = '';
  byId<HTMLInputElement>('map-address-edit-order-id').value = String(orderId);
  showCurrentAddress(order);
  queryBox().value = address;
  byId<HTMLInputElement>('map-address-detail').value = '';
  showStatus('');
  byId('map-address-results').textContent = '';
  showModal(modal);

  // 창이 다 열린 뒤에 해야 검색어 칸에 커서가 놓인다.
  setTimeout(() => {
    if (address.trim()) void doMapAddressSearch(address);
    queryBox().focus();
  }, 300);
}

function makePlaceButton(place: Place): HTMLButtonElement {
  const base = place.road_address_name || place.address_name || '-';
  const main = place.building_name ? `${base}, ${place.building_name}` : base;
  const sub = [place.building_name, place.region_3depth_name].filter(Boolean).join(' · ');
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'list-group-item list-group-item-action text-start';
  setHtml(button, html`
    <div class="fw-semibold">${main}</div>
    ${sub ? html`<div class="small text-muted">${sub}</div>` : NOTHING}`);
  button.addEventListener('click', () => {
    selectedModalAddress = main;
    queryBox().value = main;
    byId('map-address-results').querySelectorAll('.list-group-item').forEach((item) => {
      item.classList.toggle('active', item === button);
    });
  });
  return button;
}

async function doMapAddressSearch(query: string): Promise<void> {
  if (!query.trim()) {
    showStatus('검색어를 입력하세요.');
    return;
  }
  selectedModalAddress = '';
  const resultsEl = byId('map-address-results');
  showStatus('검색 중...');
  resultsEl.textContent = '';
  try {
    const params = new URLSearchParams({ q: query.trim(), size: '10' });
    const response = await fetch(`/api/address/search?${params}`);
    const data = await response.json() as { success?: boolean; message?: string; results?: Place[] | null };
    if (!data.success) {
      showStatus(data.message || '검색 실패');
      return;
    }
    const results = data.results || [];
    if (results.length === 0) {
      showStatus('검색 결과가 없습니다. 다른 검색어로 시도하거나 직접 입력하세요.');
      return;
    }
    showStatus(`${results.length}건 검색됨. 주소를 선택한 뒤 상세주소를 입력하고 '주소 수정 적용' 버튼을 누르세요.`);
    resultsEl.append(...results.map(makePlaceButton));
  } catch (error) {
    console.error('주소 검색 오류:', error);
    showStatus(`검색 실패: ${(error as Error).message}`);
  }
}

/** 고르거나 적은 주소에 상세주소를 붙인다. */
function writtenAddress(): string {
  const main = (selectedModalAddress || queryBox().value).trim();
  const detail = byId<HTMLInputElement>('map-address-detail').value.trim();
  return detail ? `${main} ${detail}` : main;
}

function savedText(saved: Saved): string {
  if (saved.geocode_queued) {
    return '주소가 저장되었습니다.\n\n지오코딩은 백그라운드에서 처리 중입니다. 잠시 후 지도를 새로고침하면 마커가 표시됩니다.';
  }
  if (saved.conversion_status === 'failed') {
    return '주소가 수정되었으나 좌표 변환에 실패했습니다.\n\n다른 주소로 다시 시도해주세요.';
  }
  return '주소가 성공적으로 수정되었습니다.\n\n지도에 마커가 표시됩니다.';
}

/** 저장된 주소를 목록과 지도에 옮기고 창을 닫는다. */
function showSaved(orderId: number, address: string, saved: Saved): void {
  const order = findOrder(orderId);
  if (order) {
    order.address = address;
    order.conversion_status = saved.conversion_status || 'pending';
    order.latitude = saved.latitude ?? null;
    order.longitude = saved.longitude ?? null;
  }
  updateOrderList(currentOrders);
  void loadMap();
  hideModal(byId('mapAddressSearchModal'));
  alert(savedText(saved));
}

async function saveAddress(orderId: number, address: string): Promise<void> {
  const response = await fetch(`/api/orders/${orderId}/update_address`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ address }),
  });
  const saved = await response.json().catch(() => null) as Saved | null;
  if (response.ok && saved?.success) {
    showSaved(orderId, address, saved);
    return;
  }
  const reason = serverErrorText(response.status, saved);
  alert(`주소 수정 실패: ${reason}`);
  showStatus(`오류: ${reason}`);
}

async function applyAddressEdit(): Promise<void> {
  const orderId = byId<HTMLInputElement>('map-address-edit-order-id').value;
  if (!orderId) {
    alert('주문 ID가 없습니다.');
    return;
  }
  const address = writtenAddress();
  if (!address) {
    alert('주소를 입력하거나 검색 결과에서 선택해주세요.');
    return;
  }
  if (!confirm(`주문 #${orderId}의 주소를 다음으로 수정하시겠습니까?\n\n${address}`)) return;

  showStatus('주소를 저장하는 중...');
  const applyButton = byId<HTMLButtonElement>('map-address-apply-btn');
  applyButton.disabled = true;
  try {
    await saveAddress(Number(orderId), address);
  } catch (error) {
    console.error('주소 수정 오류:', error);
    const reason = (error as Error).message;
    alert(`주소 수정 중 오류가 발생했습니다: ${reason}`);
    showStatus(`오류: ${reason}`);
  } finally {
    applyButton.disabled = false;
  }
}

/** 주소 창의 검색 단추 · 엔터 · 적용 단추를 단다. */
export function startAddressEdit(leaving: AbortSignal): void {
  const search = (): void => void doMapAddressSearch(queryBox().value);
  document.getElementById('map-address-search-btn')?.addEventListener('click', search, { signal: leaving });
  document.getElementById('map-address-query')?.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter') return;
    event.preventDefault();
    search();
  }, { signal: leaving });
  document.getElementById('map-address-apply-btn')?.addEventListener('click', () => void applyAddressEdit(), { signal: leaving });
}
