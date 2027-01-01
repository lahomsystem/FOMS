/**
 * 급한 알림을 줄 세워 화면을 덮는 빨간 창으로 하나씩 띄운다.
 *
 * 확인을 눌러야만 닫힌다. 같은 알림은 한 번만 띄우고, 다른 탭에서 확인한 것은 여기서도 닫는다.
 */
import { create, type TrapState } from './urgent_keytrap';
import { buildWindow, idOf, sharedSound, writeCount, writeError, writeItem, type UrgentItem, type UrgentWindow } from './urgent_view';

type Page = Window & {
  FOMSNotificationWrite?: { fetch?: (url: string, options: RequestInit) => Promise<Response> };
  FOMSNotificationBadge?: { refresh?: (options: { force: boolean }) => void };
  fomsCsrfToken?: () => string;
  FOMS_DEBUG?: boolean;
};

interface Socket {
  on(name: string, listener: (data: UrgentItem) => void): void;
  __fomsUrgentBound?: boolean;
}

interface Answer { success?: boolean; error?: unknown; message?: unknown; data?: { items?: unknown } | null }

const page = window as Page;
const MIN_INTERVAL_MS = 30000;
/** 바로 앞에서 받았어도 다시 받아야 하는 때. */
const ALWAYS = ['socket-connect', 'sw-click'];

/** 맨 앞이 지금 보이는 알림이다. */
const queue: UrgentItem[] = [];
const acked = new Set<string>();
let lastResyncAt = 0;
let inFlight = false;
let current: UrgentWindow | null = null;
let shownItem: UrgentItem | null = null;
let prevFocus: Element | null = null;
let busy = false;
let channel: BroadcastChannel | null = null;

const toggleKeys = create((): TrapState => current ?? { overlay: null, refs: null });

function indexOfId(id: string): number {
  return id ? queue.findIndex((item) => idOf(item) === id) : -1;
}

function openWindow(): UrgentWindow {
  prevFocus = document.activeElement;
  current = buildWindow(() => { void confirmCurrent(); }, openOrder);
  document.body.appendChild(current.overlay);
  toggleKeys(true);
  return current;
}

function closeWindow(): void {
  sharedSound()?.stop();
  if (current) {
    current.overlay.remove();
    toggleKeys(false);
  }
  current = null;
  shownItem = null;
  try {
    (prevFocus as HTMLElement | null)?.focus?.();
  } catch (e) {
    // 그새 사라진 단추면 초점을 돌려줄 곳이 없다.
  }
  prevFocus = null;
}

export function render(): void {
  const item = queue[0];
  if (!item) { closeWindow(); return; }
  if (!document.body) return;
  const view = current ?? openWindow();
  writeCount(view.refs, queue.length);
  // 뒤에 줄 선 수만 바뀌었으면 확인을 보내는 중일 수 있으니 나머지는 그대로 둔다.
  if (shownItem === item) return;
  shownItem = item;
  writeItem(view, item);
  busy = false;
  view.refs.btn.focus();
  sharedSound()?.start(item.notification_type);
  document.dispatchEvent(new CustomEvent('foms:urgent-shown', { detail: item }));
}

function removeId(id: string): void {
  const index = indexOfId(id);
  if (index < 0) return;
  queue.splice(index, 1);
  render();
}

function showError(text: string): void {
  busy = false;
  if (current) writeError(current.refs, text);
}

function postAck(id: string): Promise<Response> {
  const url = `/erp/api/notifications/${encodeURIComponent(id)}/ack`;
  const headers: Record<string, string> = { Accept: 'application/json' };
  const write = page.FOMSNotificationWrite;
  if (typeof write?.fetch === 'function') return write.fetch(url, { method: 'POST', headers });
  headers['X-FOMS-Notification-Write'] = '1';
  if (typeof page.fomsCsrfToken === 'function') headers['X-CSRF-Token'] = page.fomsCsrfToken();
  return window.fetch(url, { method: 'POST', headers, credentials: 'same-origin' });
}

function finish(id: string, goUrl?: string): void {
  acked.add(id);
  document.dispatchEvent(new CustomEvent('foms:urgent-acked', { detail: queue[indexOfId(id)] || { notification_id: id } }));
  removeId(id);
  page.FOMSNotificationBadge?.refresh?.({ force: true });
  broadcastAck(id);
  if (goUrl) window.location.assign(goUrl);
}

async function confirmCurrent(goUrl?: string): Promise<void> {
  if (busy || !queue.length || !current) return;
  sharedSound()?.stop();
  const id = idOf(queue[0]);
  // 번호가 없는 경고는 서버에 남길 것이 없으니 닫기만 한다.
  if (!id) { queue.shift(); render(); return; }
  busy = true;
  current.refs.btn.disabled = true;
  current.refs.open.disabled = true;
  try {
    const response = await postAck(id);
    if (response.status === 401 || response.redirected) {
      // 다시 로그인하면 이 알림이 또 뜬다.
      showError('로그인이 풀렸습니다. 다시 로그인해 주세요.');
      window.location.reload();
      return;
    }
    // 지워졌거나 내 것이 아닌 알림이면 확인할 수 없으니, 영영 못 닫지 않게 그냥 닫는다.
    const data: Answer | null = response.status === 404 ? { success: true } : await response.json();
    if (data?.success) finish(id, goUrl);
    else showError(String(data?.error || data?.message || '확인 처리에 실패했습니다. 다시 눌러 주세요.'));
  } catch (e) {
    console.warn('[urgent-alert] 확인 처리 오류:', e);
    showError('확인 처리 중 오류가 났습니다. 인터넷 연결을 확인하고 다시 눌러 주세요.');
  }
}

/** 확인을 남긴 뒤에 그 알림의 주문으로 옮겨 간다. */
function openOrder(): void {
  const id = idOf(queue[0]);
  if (id) void confirmCurrent(`/erp/notifications/${encodeURIComponent(id)}/open`);
}

/** 다른 탭과 확인한 것을 주고받는다. 이런 길이 없는 브라우저에서는 탭마다 따로 확인한다. */
export function openChannel(): void {
  try {
    if (typeof window.BroadcastChannel === 'function') channel = new BroadcastChannel('foms-urgent');
  } catch (e) {
    channel = null;
  }
  if (!channel) return;
  channel.onmessage = ({ data }: MessageEvent<(UrgentItem & { type?: string }) | null>) => {
    if (data?.type === 'ack') dismiss(data.notification_id);
  };
}

function broadcastAck(id: string): void {
  try {
    channel?.postMessage({ type: 'ack', notification_id: id });
  } catch (e) {
    console.warn('[urgent-alert] 탭 간 전송 실패:', e);
  }
}

/** 다른 곳에서 확인했거나 끝난 알림을 뺀다. 나중에 다시 와도 띄우지 않는다. */
export function dismiss(notificationId?: number | string | null): void {
  const id = String(notificationId ?? '');
  if (!id) return;
  acked.add(id);
  removeId(id);
}

export function show(data?: UrgentItem | null): boolean {
  if (!data || typeof data !== 'object') return false;
  const id = idOf(data);
  if (id && (acked.has(id) || indexOfId(id) >= 0)) return false;
  queue.push(data);
  if (document.body) render();
  else document.addEventListener('DOMContentLoaded', render, { once: true });
  return true;
}

/** 급한 알림이면 띄우고 참을 돌려준다. 이미 띄운 것이어도 참이다. */
export function handle(data?: UrgentItem | null): boolean {
  if (data?.urgent !== true) return false;
  show(data);
  return true;
}

/** 화면을 닫아 둔 동안 온 급한 알림을 받아 온다. */
export async function resync(reason?: string): Promise<void> {
  const now = Date.now();
  if (inFlight || (!ALWAYS.includes(reason ?? '') && now - lastResyncAt < MIN_INTERVAL_MS)) return;
  lastResyncAt = now;
  inFlight = true;
  try {
    const response = await window.fetch('/erp/api/notifications/pending-urgent', { credentials: 'same-origin', headers: { Accept: 'application/json' } });
    const answer: Answer | null = await response.json();
    const items = answer?.success ? answer.data?.items : null;
    if (!Array.isArray(items)) return;
    items.filter((item) => item && typeof item === 'object').forEach((item) => show({ urgent: true, ...item }));
  } catch (e) {
    if (page.FOMS_DEBUG) console.warn(`[urgent-alert] 재조회 실패(${reason}):`, e);
  } finally {
    inFlight = false;
  }
}

/** 기기 알림을 눌러 들어왔을 때 그 알림을 맨 앞에 띄운다. */
export function openFromPush(notificationId?: number | string | null): void {
  const index = indexOfId(String(notificationId ?? ''));
  if (index < 0) { void resync('sw-click'); return; }
  queue.unshift(...queue.splice(index, 1));
  render();
}

export function bindSocket(socket?: Socket | null): void {
  if (!socket || typeof socket.on !== 'function' || socket.__fomsUrgentBound) return;
  socket.__fomsUrgentBound = true;
  socket.on('erp_notification', handle);
  socket.on('connect', () => { void resync('socket-connect'); });
}
