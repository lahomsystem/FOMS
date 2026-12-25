/** 지도 위쪽의 날짜 · 상태 · 담당자 · 검색 칸과 AS · 출고 지도의 거르기 단추를 다룬다. */
import { html, setHtml } from '../../shell/html';
import { loadMap } from './load-map';
import { part } from './notices';
import { STATUS_NAMES } from './state';

type Field = HTMLInputElement | HTMLSelectElement;

/** 지금 칸에 적힌 값. */
export interface Filters {
  date: string;
  status: string;
  manager: string;
  search: string;
}

function localDateIso(): string {
  const d = new Date();
  return [
    d.getFullYear(),
    String(d.getMonth() + 1).padStart(2, '0'),
    String(d.getDate()).padStart(2, '0'),
  ].join('-');
}

const urlParams = new URLSearchParams(window.location.search);
const initialDate = urlParams.get('date') || localDateIso();
export const dashboardParam = urlParams.get('dashboard') || '';
const initialStatus = dashboardParam === 'measurement' ? 'ALL' : (urlParams.get('status') || 'ALL');
const initialManager = urlParams.get('manager') || '';
const initialSearch = urlParams.get('q') || urlParams.get('search') || '';
/** 내 주문만 보다가 지도를 열었으면 지도도 내 주문만 보인다. */
export const initialMine = urlParams.get('mine') || '';
/** AS 지도는 날짜를 가리지 않고 끝나지 않은 AS 를 모두 보인다. */
export const isAsMap = dashboardParam === 'as';
/** 출고 지도는 출고 표의 번호를 핀에 그대로 적는다. */
export const isShipMap = dashboardParam === 'shipment';
const shipMarks = isShipMap ? (urlParams.get('o') || '') : '';
const initialBucket = isAsMap ? (urlParams.get('bucket') || '') : '';

/** 출고 표의 번호는 표를 연 그 날짜에만 맞으므로, 날짜를 바꾸면 보내지 않는다. */
export function applyShipMarks(params: URLSearchParams, dateFilter: string): void {
  if (isShipMap && shipMarks && dateFilter === initialDate) params.set('o', shipMarks);
}

/** AS 지도에서 주문 상세를 누르면 지도는 두고 새 탭에 AS 화면을 연다. */
export const asDetailHandler = isAsMap
  ? (orderId: number): void => { window.open(`/erp/as?focus_order=${encodeURIComponent(orderId)}`, '_blank'); }
  : null;

export const AS_FILTER_IDS = ['as-bucket-filter', 'as-avail-days-filter', 'as-avail-time-filter',
  'manager-filter', 'map-search-input'] as const;

/** 거르고 있는 칸에 색을 입히고, 하나라도 있으면 초기화 단추를 보인다. */
export function syncAsFilterChips(): void {
  if (!isAsMap) return;
  let anyActive = false;
  for (const id of AS_FILTER_IDS) {
    const field = document.getElementById(id) as Field | null;
    field?.classList.toggle('filter-active', field.value !== '');
    if (field?.value) anyActive = true;
  }
  const reset = document.getElementById('map-filter-reset');
  if (reset) reset.style.display = anyActive ? '' : 'none';
}

export function resetMapFilters(): void {
  for (const id of AS_FILTER_IDS) {
    const field = document.getElementById(id) as Field | null;
    if (field) field.value = '';
  }
  syncAsFilterChips();
  loadMap();
}

/** AS 지도에서 고른 분류. 전체면 빈 글이다. */
function currentAsBucket(): string {
  return isAsMap ? part<Field>('as-bucket-filter').value : '';
}

export function readFilters(): Filters {
  return {
    date: part<Field>('date-filter').value,
    status: dashboardParam === 'measurement' ? 'ALL' : (part<Field>('status-filter').value || 'ALL'),
    manager: part<Field>('manager-filter').value.trim(),
    search: part<Field>('map-search-input').value.trim(),
  };
}

export function applyMapCommonParams(params: URLSearchParams, dateFilter: string, statusFilter: string): void {
  if (!isAsMap) {
    params.set('date', dateFilter);
    params.set('status', statusFilter);
    return;
  }
  params.set('status', 'ALL');
  const bucket = currentAsBucket();
  const availDays = part<Field>('as-avail-days-filter').value;
  const availTime = part<Field>('as-avail-time-filter').value;
  if (bucket) params.set('bucket', bucket);
  if (availDays) params.set('avail_days', availDays);
  if (availTime) params.set('avail_time', availTime);
}

const BUCKET_LABELS: Readonly<Record<string, string>> = {
  visit_confirmed: '방문 확정',
  pending: '미결',
  unassigned: '아직 미정',
  paid_unconfirmed: '유상 미확정',
};

function mapName(date: string, status: string): string {
  if (isAsMap) {
    const bucket = currentAsBucket();
    return `AS 미완료 주문 지도${bucket ? ` - ${BUCKET_LABELS[bucket] || bucket}` : ''}`;
  }
  if (isShipMap) return `${date} 출고 위치 지도`;
  return `${date} - ${STATUS_NAMES[status] || '모든 상태'} 주문 지도`;
}

export function updateHeaderTitle({ date, status, manager, search }: Filters): void {
  const title = document.querySelector('.header-title') as HTMLElement;
  const managerText = manager ? ` / 담당자: ${manager}` : '';
  const searchText = search ? ` / 검색: "${search}"` : '';
  setHtml(title, html`
    <i class="fas fa-map-marked-alt"></i>
    ${mapName(date, status)}${managerText}${searchText}`);
}

function configureStatusFilter(): void {
  const select = part<HTMLSelectElement>('status-filter');
  const fixed = dashboardParam === 'measurement' || isAsMap;
  if (fixed) {
    setHtml(select, html`<option value="ALL">전체</option>`);
    select.value = 'ALL';
  }
  select.disabled = fixed;
}

function showGroup(id: string, shown: boolean): void {
  const group = document.getElementById(id);
  if (group) group.style.display = shown ? '' : 'none';
}

/** AS 지도는 날짜와 상태 대신 AS 분류와 가능시간으로 거른다. */
function fillAsFilters(): void {
  showGroup('date-filter-group', false);
  showGroup('as-bucket-filter-group', true);
  showGroup('as-avail-filter-group', true);
  part<Field>('as-bucket-filter').value = initialBucket;
  part<Field>('as-avail-days-filter').value = urlParams.get('avail_days') || '';
  part<Field>('as-avail-time-filter').value = urlParams.get('avail_time') || '';
  document.body.classList.add('map-as-mode');
  for (const label of document.querySelectorAll('.filter-label')) {
    label.textContent = (label.textContent ?? '').replace(/:\s*$/, '');
  }
}

/** 주소에 적힌 값으로 칸을 채우고, 지도마다 쓰지 않는 칸을 숨긴다. */
export function fillFilters(): void {
  part<Field>('date-filter').value = initialDate;
  part<Field>('status-filter').value = initialStatus;
  showGroup('status-filter-group', !['measurement', 'as', 'shipment'].includes(dashboardParam));
  part<Field>('manager-filter').value = initialManager;
  part<Field>('map-search-input').value = initialSearch;
  if (isAsMap) fillAsFilters();
  syncAsFilterChips();
  configureStatusFilter();
}
