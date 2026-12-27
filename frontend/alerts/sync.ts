/** 다른 탭에서 확인한 알림 창을 닫고, 연결이 끊긴 동안 온 알림을 다시 띄운다. */

/** 확인창은 도면 확인창 스크립트가 띄운다. */
interface AlertWindow {
  handle: (item: unknown) => unknown;
  dismiss?: (id: string) => unknown;
}

interface PendingAnswer {
  success?: boolean;
  data?: { items?: unknown[] } | null;
  error?: unknown;
}

const ENDPOINT = '/erp/api/notifications/pending-interrupts';
const CHANNEL_NAME = 'foms-alerts';
const STORAGE_KEY = 'foms.alertSync.lastResyncAt';
const MIN_INTERVAL_MS = 30000;

/** 다시 받아 올 사람인지는 서버가 이 스크립트를 싣는 줄에 적어 준다. */
const RESYNC_TARGET = document.querySelector('script[data-alert-sync-target]')?.getAttribute('data-alert-sync-target') === '1';

let memoryLastAt = 0;
let inFlight = false;

function alertModule(): AlertWindow | null {
  const mod = (window as Window & { FOMSDrawingAlert?: AlertWindow }).FOMSDrawingAlert;
  return typeof mod?.handle === 'function' ? mod : null;
}

function openChannel(): BroadcastChannel | null {
  try {
    return typeof window.BroadcastChannel === 'function' ? new BroadcastChannel(CHANNEL_NAME) : null;
  } catch {
    // 통로를 못 여는 브라우저에서는 다른 탭의 창만 남는다.
    return null;
  }
}

const isEmptyId = (id: unknown): boolean => id == null || id === '';

/** 확인한 것을 다른 탭에 알리고, 다른 탭에서 확인한 것은 여기서도 닫는다. */
export function shareAcks(): void {
  const channel = openChannel();
  if (!channel) return;
  channel.onmessage = ({ data }: MessageEvent<{ type?: string; id?: unknown } | null>) => {
    if (data?.type === 'ack' && !isEmptyId(data.id)) alertModule()?.dismiss?.(String(data.id));
  };
  document.addEventListener('foms:alert-ack', (event) => {
    const id = (event as CustomEvent<{ id?: unknown } | null>).detail?.id;
    if (isEmptyId(id)) return;
    try {
      channel.postMessage({ type: 'ack', id: String(id) });
    } catch (e) {
      console.warn(`[alert-sync] ${CHANNEL_NAME} 전송 실패:`, e);
    }
  });
}

function readLastAt(): number {
  try {
    const value = parseInt(window.sessionStorage.getItem(STORAGE_KEY) || '0', 10);
    return isNaN(value) ? memoryLastAt : Math.max(value, memoryLastAt);
  } catch {
    return memoryLastAt;
  }
}

function writeLastAt(value: number): void {
  memoryLastAt = value;
  try {
    window.sessionStorage.setItem(STORAGE_KEY, String(value));
  } catch {
    // 저장을 막아 둔 창에서는 이 탭이 기억하는 값만 쓴다.
  }
}

/** 소켓이 다시 붙은 때는 끊긴 사이 온 알림을 되찾을 때라 30초를 기다리지 않는다. */
function isTooSoon(reason: string | undefined, now: number): boolean {
  return reason !== 'socket-connect' && now - readLastAt() < MIN_INTERVAL_MS;
}

function showItem(mod: AlertWindow | null, item: unknown): void {
  try {
    mod?.handle(item);
  } catch (e) {
    console.warn('[alert-sync] 확인창 표시 오류:', e);
  }
}

async function showPending(reason: string): Promise<boolean> {
  const response = await fetch(ENDPOINT, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
  const data = await response.json() as PendingAnswer | null;
  if (data?.success !== true) {
    console.warn(`[alert-sync] 재조회 실패(${reason}):`, data && data.error);
    return false;
  }
  const items = data.data?.items || [];
  const mod = alertModule();
  items.forEach((item) => showItem(mod, item));
  return true;
}

/** 아직 확인하지 않은 알림을 받아 와 띄운다. 받아 왔으면 참이다. */
export async function resync(reason?: string): Promise<boolean> {
  if (!RESYNC_TARGET || inFlight || !alertModule()) return false;
  const now = Date.now();
  if (isTooSoon(reason, now)) return false;
  writeLastAt(now);
  inFlight = true;
  try {
    return await showPending(reason || '');
  } catch (err) {
    console.warn(`[alert-sync] 재조회 오류(${reason || ''}):`, err);
    return false;
  } finally {
    inFlight = false;
  }
}
