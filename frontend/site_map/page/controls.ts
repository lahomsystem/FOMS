/** 지도 위쪽 칸과 단추, 키보드를 누른 일을 받는다. */
import { warm } from '../kakao/map';
import { closeOrderDetail } from '../phone-sheet/detail';
import { AS_FILTER_IDS, resetMapFilters, syncAsFilterChips } from './filters';
import { clearGeocodePoll } from './geocode-poll';
import { closeMap, loadMap } from './load-map';
import { setMapManagers } from './manager-edit';
import { part } from './notices';

const ACTIONS: Readonly<Record<string, () => void>> = {
  reload: () => loadMap(),
  reset: resetMapFilters,
  close: closeMap,
  'stop-poll': clearGeocodePoll,
};

interface ManagerAnswer {
  success?: boolean;
  settings?: { measurement_manager?: (string | { name?: string | null })[] | null } | null;
}

/** 담당자를 고르는 목록에 쓸 이름을 미리 받아 둔다. 못 받아도 지도는 쓸 수 있다. */
export async function loadManagerNames(): Promise<void> {
  try {
    const answer = await (await fetch('/api/erp/shipment-settings')).json() as ManagerAnswer;
    const managers = answer.success ? answer.settings?.measurement_manager : null;
    if (!Array.isArray(managers)) return;
    setMapManagers(managers.map((item) => (typeof item === 'string' ? item : item.name || '')).filter(Boolean));
  } catch (error) {
    console.warn('지도 담당자 목록 로드 실패:', error);
  }
}

function handleShortcut(event: KeyboardEvent): void {
  if (event.key === 'F5' || (event.ctrlKey && event.key === 'r')) {
    event.preventDefault();
    loadMap();
  } else if (event.key === 'Escape') {
    const detail = document.getElementById('order-detail-panel');
    if (detail && detail.style.display !== 'none') closeOrderDetail();
    else closeMap();
  }
}

function searchOnEnter(event: KeyboardEvent): void {
  if (event.key !== 'Enter') return;
  event.preventDefault();
  loadMap();
}

/** 칸을 바꾸거나 단추 · 키보드를 누르면 지도를 다시 부르게 한다. */
export function startControls(root: HTMLElement, leaving: AbortSignal): void {
  for (const id of AS_FILTER_IDS) {
    const field = document.getElementById(id);
    field?.addEventListener(field.tagName === 'SELECT' ? 'change' : 'input', syncAsFilterChips);
  }
  // 이 칸들은 바꿔도 '불러오는 중'을 띄우지 않고 목록과 핀만 다시 받는다.
  for (const id of ['date-filter', 'status-filter', 'as-bucket-filter', 'as-avail-days-filter', 'as-avail-time-filter']) {
    part(id).addEventListener('change', () => loadMap(true));
  }
  part('manager-filter').addEventListener('keydown', searchOnEnter);
  part('manager-filter').addEventListener('change', () => loadMap());
  part('map-search-input').addEventListener('keydown', searchOnEnter);
  root.addEventListener('click', (event) => {
    const button = (event.target as Element).closest<HTMLElement>('[data-map-action]');
    ACTIONS[button?.dataset.mapAction ?? '']?.();
  });
  document.addEventListener('keydown', handleShortcut, { signal: leaving });
  leaving.addEventListener('abort', clearGeocodePoll);
}

/** 카카오 지도를 미리 받게 하고 첫 지도를 부른다. */
export function openFirstMap(): void {
  warm(part('map-content').dataset.kakaoJsKey);
  loadMap();
}
