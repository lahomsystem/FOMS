/** 좌표를 찾는 중인 주문이 있으면 잠시 뒤 지도를 다시 부른다. */
import { currentOrders, setCurrentOrders } from './state';
import type { ListOrder } from './state';
import { loadMap } from './load-map';
import { part } from './notices';
import { updateOrderList } from './order-list';

let geocodePollTimeoutId: ReturnType<typeof setTimeout> | null = null;
let geocodePollRetries = 0;
// 좌표는 대부분 금방 찾으므로 처음에는 1.5초 뒤에 확인하고, 오래 걸리면 간격을 넓힌다.
const GEOCODE_POLL_INTERVALS_MS = [1500, 3000, 6000, 12000, 20000] as const;
const GEOCODE_POLL_MAX_RETRIES = GEOCODE_POLL_INTERVALS_MS.length;

// 좌표를 새로 찾은 회차는 재시도 횟수로 세지 않는다. 주문이 많으면 하나씩 찾는 데 오래 걸려, 세면 도중에 그만두게 된다.
// 그 대신 전체 회차와 걸린 시간에 끝을 둔다.
let geocodePollRounds = 0;
let geocodePollStartedAt = 0;
const GEOCODE_POLL_MAX_ROUNDS = 120;
const GEOCODE_POLL_MAX_ELAPSED_MS = 300000;

export function isPending(order: ListOrder): boolean {
  return order.conversion_status === 'pending';
}

/** 다음 확인까지 기다릴 시간. */
function geocodePollDelayMs(): number {
  const index = Math.max(0, Math.min(geocodePollRetries, GEOCODE_POLL_MAX_RETRIES) - 1);
  return GEOCODE_POLL_INTERVALS_MS[index] ?? GEOCODE_POLL_INTERVALS_MS[0];
}

function geocodePollProgressText(pendingCount: number, delayMs: number): string {
  return `주소 변환 중... ${pendingCount}건 남음 (${delayMs / 1000}초 후 갱신)`;
}

function stopCounting(): void {
  if (geocodePollTimeoutId) {
    clearTimeout(geocodePollTimeoutId);
    geocodePollTimeoutId = null;
  }
  geocodePollRetries = 0;
  geocodePollRounds = 0;
  geocodePollStartedAt = 0;
}

export function clearGeocodePoll(): void {
  stopCounting();
  const banner = document.getElementById('geocode-poll-banner');
  if (!banner) return;
  banner.style.display = 'none';
  // 실패를 알리느라 바꾼 색과 멈춘 아이콘을 되돌려, 다음에 다시 보일 때 처음 모습이 되게 한다.
  banner.classList.remove('alert-warning');
  banner.classList.add('alert-info');
  banner.querySelector('.fa-sync-alt')?.classList.add('fa-spin');
}

/** 끝까지 기다려도 좌표를 못 찾은 주문이 있으면, 배너를 숨기지 않고 경고색으로 바꿔 알린다. */
function geocodePollFailed(): void {
  stopCounting();
  const banner = document.getElementById('geocode-poll-banner');
  if (banner) {
    banner.classList.remove('alert-info');
    banner.classList.add('alert-warning');
    banner.style.display = 'block';
    banner.querySelector('.fa-sync-alt')?.classList.remove('fa-spin');
  }
  const text = document.getElementById('geocode-poll-text');
  if (text) text.textContent = '일부 주소가 변환되지 않았습니다. 목록에서 주소를 확인하세요.';
}

/** 남은 건수를 배너에 보이고, 잠시 뒤 목록만 조용히 다시 받는다. */
function checkAgainLater(pendingCount: number): void {
  const delay = geocodePollDelayMs();
  const banner = document.getElementById('geocode-poll-banner');
  if (banner) banner.style.display = 'block';
  const text = document.getElementById('geocode-poll-text');
  if (text) text.textContent = geocodePollProgressText(pendingCount, delay);
  geocodePollTimeoutId = setTimeout(() => loadMap(true), delay);
}

/** 다시 받은 목록을 보고 더 기다릴지 정한다. `resolved` 는 이번에 좌표를 새로 찾은 주문이 있는지다. */
export function continueGeocodePoll(resolved: boolean): void {
  const pendingCount = currentOrders.filter(isPending).length;
  if (!geocodePollStartedAt) geocodePollStartedAt = Date.now();
  geocodePollRounds += 1;
  const exhausted = geocodePollRounds >= GEOCODE_POLL_MAX_ROUNDS
    || Date.now() - geocodePollStartedAt >= GEOCODE_POLL_MAX_ELAPSED_MS;
  // 새로 찾은 것이 있어도 간격은 줄이지 않는다. 줄이면 서버를 쉬지 않고 부르게 된다.
  if (!resolved) geocodePollRetries += 1;
  if (pendingCount === 0) clearGeocodePoll();
  else if (exhausted || geocodePollRetries > GEOCODE_POLL_MAX_RETRIES) geocodePollFailed();
  else checkAgainLater(pendingCount);
}

/** 지도를 새로 그린 뒤 목록을 채우고, 좌표를 찾는 중인 주문이 있으면 기다리기 시작한다. */
export function applyOrdersAndPoll(orders: ListOrder[] | null | undefined): void {
  setCurrentOrders(orders || []);
  updateOrderList(currentOrders);
  part('order-count-badge').textContent = String(currentOrders.length);

  const pendingCount = currentOrders.filter(isPending).length;
  if (pendingCount === 0) {
    clearGeocodePoll();
    return;
  }
  geocodePollRetries = 1;
  geocodePollRounds = 0;
  geocodePollStartedAt = Date.now();
  checkAgainLater(pendingCount);
}
