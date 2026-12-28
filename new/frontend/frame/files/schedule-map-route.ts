/** 자동차 경로를 받아 거리 · 시간 · 통행료 칸을 채운다. */
import { html, setHtml } from '../../shell/html';
import { shown, type Spot } from './schedule-map-draw';

type Coords = [number, number][];
type Text = string | number | null | undefined;

interface Route {
  route_coords?: Coords;
  summary?: { distance_text?: Text; duration_text?: Text; toll_text?: Text };
  distance_km?: Text;
  duration_min?: Text;
}

interface Answer {
  success?: boolean;
  data?: Route | null;
  error?: unknown;
}

const answers = new Map<string, Answer>();

function routeKey(from: Spot, to: Spot): string {
  return [from.lat, from.lng, to.lat, to.lng].map((value) => Number(value).toFixed(6)).join(',');
}

async function fetchRoute(key: string, from: Spot, to: Spot): Promise<Answer | null> {
  const response = await fetch(
    `/api/calculate_route?start_lat=${encodeURIComponent(from.lat)}&start_lng=${encodeURIComponent(from.lng)}`
    + `&end_lat=${encodeURIComponent(to.lat)}&end_lng=${encodeURIComponent(to.lng)}`,
  );
  if (response.status === 429) throw new Error('RATE_LIMIT');
  const answer = await response.json() as Answer | null;
  if (answer && answer.success) answers.set(key, answer);
  return answer;
}

function showRoute(box: Element, route: Route, from: Spot, to: Spot): void {
  const summary = route.summary || {};
  const distance = summary.distance_text != null ? summary.distance_text : `${route.distance_km}km`;
  const duration = summary.duration_text != null ? summary.duration_text : `${route.duration_min || 0}분`;
  const toll = summary.toll_text != null ? summary.toll_text : '—';
  setHtml(box, html`<div class="schedule-map-route-info">
<h6><i class="fas fa-car-side me-1"></i> 경로 정보</h6>
<div class="mb-1"><strong>출발:</strong> ${from.address}</div>
<div class="mb-1"><strong>도착:</strong> ${to.address}</div>
<div class="mb-1"><strong>거리:</strong> ${distance}</div>
<div class="mb-1"><strong>소요시간:</strong> ${duration}</div>
<div><strong>통행료:</strong> ${toll}</div>
</div>`);
}

function showFailure(box: Element, error: unknown, scoreText: string): void {
  const message = (error as Error | null)?.message === 'RATE_LIMIT'
    ? '요청 한도에 도달했습니다. 잠시 후 다시 시도해 주세요.'
    : '자동차 경로를 계산하지 못했습니다. 직선거리를 참고해 주세요.';
  const hint = scoreText ? html`<p class="mb-0 small mt-2">직선거리 참고: ${scoreText}</p>` : null;
  setHtml(box, html`<div class="alert alert-warning mb-0" role="alert">
<strong>경로 계산 실패</strong>
<p class="mb-0 small">${message}</p>
${hint}
</div>`);
}

/** 길 좌표를 돌려준다. 받지 못했거나 그사이 창을 다시 열었으면 null. */
export async function loadRoute(box: Element, from: Spot, to: Spot, scoreText: string, turn: number): Promise<Coords | null> {
  try {
    const key = routeKey(from, to);
    const answer = await (answers.get(key) || fetchRoute(key, from, to));
    if (turn !== shown.turn) return null;
    const route = answer && answer.success ? answer.data : null;
    if (route && route.route_coords && route.route_coords.length > 0) {
      showRoute(box, route, from, to);
      return route.route_coords;
    }
    throw new Error(answer && answer.error ? String(answer.error) : 'ROUTE_FAIL');
  } catch (error) {
    // 서버 까닭(키를 넣지 않은 것 따위)은 콘솔에만 남긴다.
    console.warn('[foms-schedule-map] 경로 계산 실패', error);
    if (turn === shown.turn) showFailure(box, error, scoreText);
    return null;
  }
}
