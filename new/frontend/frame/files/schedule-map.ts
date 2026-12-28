/**
 * AS 화면과 출고 화면이 함께 쓰는 일정 지도 창. 기준 지점에서 시공지까지의 길을 카카오 지도에 그린다.
 * 창 요소는 부르는 쪽이 넘긴다. 화면이 창을 body 로 옮기기 때문에 id 로 찾으면 옛 창을 잡을 수 있다.
 */
import { ask, offer } from '../../shell/hub';
import { drawRoute, drawSpots, shown, type Spot } from './schedule-map-draw';
import { loadKakaoSdk, type KakaoMap } from './schedule-map-kakao';
import { loadRoute } from './schedule-map-route';

declare const bootstrap: { Modal: { getOrCreateInstance(element: Element): { show(): void } } };

interface Options {
  modalEl?: HTMLElement;
  containerEl?: HTMLElement;
  routeInfoEl?: Element;
  kakaoJsKey?: string;
  ref?: Spot;
  target?: Spot;
  scoreText?: string;
}

interface Asked {
  from: Spot;
  to: Spot;
  turn: number;
  routeBox: Element;
  scoreText: string;
  jsKey: string | undefined;
}

const WAITING = '<div class="text-center text-muted py-3"><div class="spinner-border spinner-border-sm me-2" role="status"></div>경로 계산 중...</div>';

const isPoint = (spot: Spot): boolean => Number.isFinite(Number(spot.lat)) && Number.isFinite(Number(spot.lng));

function warnNoMap(container: Element): void {
  const warning = document.createElement('div');
  warning.className = 'schedule-map-unavailable';
  warning.textContent = '지도를 불러오지 못했습니다. 아래 경로 정보를 확인해 주세요.';
  container.textContent = '';
  container.appendChild(warning);
}

async function readyMap(container: HTMLElement, asked: Asked): Promise<KakaoMap | null> {
  const ready = await loadKakaoSdk(asked.jsKey || container.dataset.kakaoJsKey || '');
  if (asked.turn !== shown.turn || !container.isConnected) return null;
  if (ready) return drawSpots(container, asked.from, asked.to);
  warnNoMap(container);
  return null;
}

// 지도와 경로 조회는 따로 돈다. 지도가 막힌 곳에서도 거리와 시간은 보이고, 길은 둘 다 됐을 때만 긋는다.
function draw(container: HTMLElement, asked: Asked): void {
  const both = [readyMap(container, asked), loadRoute(asked.routeBox, asked.from, asked.to, asked.scoreText, asked.turn)] as const;
  void Promise.all(both).then(([map, coords]) => {
    if (!map || !coords || asked.turn !== shown.turn || shown.map !== map) return;
    drawRoute(map, coords);
  });
}

function whenShown(modal: HTMLElement, options: Options, asked: Asked): void {
  if (asked.turn !== shown.turn) return;
  const container = options.containerEl || modal.querySelector<HTMLElement>('#scheduleMapContainer');
  if (!container) return;
  container.textContent = '';
  shown.map = null;
  // 카카오 지도에는 없애는 기능이 없어, 창을 닫을 때 칸을 비운다.
  modal.addEventListener('hidden.bs.modal', () => {
    shown.map = null;
    container.textContent = '';
  }, { once: true });
  draw(container, asked);
}

function open(options?: Options): void {
  const given: Options = options || {};
  const modal = given.modalEl;
  const from = given.ref || ({} as Spot);
  const to = given.target || ({} as Spot);
  if (!modal || typeof bootstrap === 'undefined' || !isPoint(from) || !isPoint(to)) return;
  const routeBox = given.routeInfoEl || modal.querySelector('#scheduleMapRouteInfo');
  if (!routeBox) return;
  const asked: Asked = { from, to, routeBox, turn: ++shown.turn, scoreText: given.scoreText || '', jsKey: given.kakaoJsKey };
  routeBox.innerHTML = WAITING;
  modal.addEventListener('shown.bs.modal', () => whenShown(modal, given, asked), { once: true });
  bootstrap.Modal.getOrCreateInstance(modal).show();
}

// 화면 조각이 바뀌어 이 파일이 다시 돌아도 처음 것이 계속 일해, 받아 둔 길과 차례 번호가 한 벌이다.
if (!ask('FOMS_SCHEDULE_MAP')) offer('FOMS_SCHEDULE_MAP', { open }, { forOldScripts: true });
