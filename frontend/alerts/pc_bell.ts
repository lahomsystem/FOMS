/** PC 화면 위쪽 종과 그 아래로 열리는 알림 목록. */
import { html, setHtml, type Html } from '../shell/html';

interface Notice {
  id: number;
  order_id?: number | null;
  notification_type?: string | null;
  deep_link_url?: string | null;
  title?: string | null;
  message?: string | null;
  created_at?: string | null;
  target_manager_name?: string | null;
  target_team?: string | null;
  is_read?: boolean;
}

/** 시공 화면의 옛 스크립트도 같은 이름을 걸어, 나중에 실린 쪽이 목록을 움직인다. 열렸는지도 `window` 에 두어 함께 본다. */
export type BellPage = Window & {
  notificationPanelOpen?: boolean;
  toggleNotificationPanel: () => void;
  handleNotificationClick: (id: number, deepLinkUrl: string) => unknown;
  FOMSNotificationWrite?: { fetch: (url: string, options: RequestInit) => Promise<Response> };
  FOMSNotificationBadge?: {
    refresh?: (options: { force: boolean; reason: string }) => unknown;
    subscribe?: (name: string, listener: (count: number) => void) => unknown;
    startPolling: () => void;
  };
};

const page = window as unknown as BellPage;

function renderNotificationBadge(count: number): void {
  const badge = document.getElementById('notification-badge');
  if (!badge) return;
  if (count > 0) {
    badge.textContent = count > 99 ? '99+' : String(count);
    badge.style.display = 'block';
  } else {
    badge.style.display = 'none';
  }
}

export async function loadNotificationBadge(force?: boolean): Promise<unknown> {
  if (typeof page.FOMSNotificationBadge?.refresh !== 'function') return undefined;
  return page.FOMSNotificationBadge.refresh({ force: !!force, reason: 'erp-dashboard' });
}

function formatNotificationTime(dateStr: string | null | undefined): string {
  if (!dateStr) return '';
  const seconds = (Date.now() - new Date(dateStr.replace(' ', 'T')).getTime()) / 1000;
  if (seconds < 60) return '방금';
  if (seconds < 3600) return `${Math.floor(seconds / 60)}분 전`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}시간 전`;
  if (seconds < 604800) return `${Math.floor(seconds / 86400)}일 전`;
  return dateStr.split(' ')[0]!;
}

function targetText({ target_manager_name: manager, target_team: team }: Notice): string {
  if (manager) return `담당: ${manager}`;
  return team ? `팀: ${team}` : '';
}

function itemHtml(n: Notice): Html {
  return html`
    <div class="notification-item ${n.is_read ? '' : 'notification-item--unread'}" data-notification-id="${n.id}"
      data-order-id="${n.order_id || ''}" data-notification-type="${n.notification_type}" data-deep-link="${n.deep_link_url}"
      role="button" tabindex="0">
      <div class="notification-item__header">
        <span class="notification-item__title">${n.title || ''}</span>
        <span class="notification-item__time">${formatNotificationTime(n.created_at)}</span>
      </div>
      <div class="notification-item__message">${n.message || ''}</div>
      <div class="notification-item__target">${targetText(n)}</div>
    </div>`;
}

const emptyHtml = (text: string): Html => html`<div class="notification-empty">${text}</div>`;

/** 목록 자리에 넣을 것. 지금 보이는 목록을 그대로 두어야 하거나, 못 받았는데 알릴 자리가 없으면 null 이다. */
async function fetchList(hasList: boolean): Promise<Html | null> {
  const res = await fetch('/erp/api/notifications?limit=20');
  const failed = (text: string): Html | null => (hasList ? emptyHtml(text) : null);
  if (!res.ok) return res.status === 429 ? failed('요청이 많아 잠시 후 다시 시도해 주세요.') : null;
  if (!(res.headers.get('content-type') || '').includes('application/json')) return failed('알림을 불러올 수 없습니다.');
  const data = await res.json() as { success?: boolean; notifications?: Notice[] | null };
  if (!data.success || !data.notifications?.length) return emptyHtml('알림이 없습니다.');
  return html`${data.notifications.map(itemHtml)}`;
}

export async function loadNotifications(): Promise<void> {
  const list = document.getElementById('notification-list');
  try {
    const content = await fetchList(!!list);
    if (content) setHtml(list!, content);
  } catch (e) {
    console.error('Load notifications error:', e);
  }
}

export function onItemClick(ev: MouseEvent): void {
  const item = (ev.target as Element).closest('#notification-list .notification-item[data-notification-id]');
  if (!item) return;
  ev.preventDefault();
  const id = parseInt(item.getAttribute('data-notification-id')!, 10);
  page.handleNotificationClick(id, item.getAttribute('data-deep-link') || '');
}

export function toggleNotificationPanel(): void {
  const panel = document.getElementById('notification-panel')!;
  page.notificationPanelOpen = !page.notificationPanelOpen;
  panel.style.display = page.notificationPanelOpen ? 'block' : 'none';
  if (page.notificationPanelOpen) void loadNotifications();
}

/** 읽음을 남기고 옮겨 간다. 갈 곳은 서버가 정하고, 정하지 않았으면 알림을 여는 주소로 간다. */
export async function handleNotificationClick(notificationId: number, deepLinkUrl?: string): Promise<void> {
  try {
    await page.FOMSNotificationWrite!.fetch(`/erp/api/notifications/${notificationId}/read`, { method: 'POST' });
    void loadNotificationBadge(true);
    window.location.href = deepLinkUrl || `/erp/notifications/${encodeURIComponent(notificationId)}/open`;
  } catch (e) {
    console.error('Notification click error:', e);
  }
}

export async function markAllNotificationsRead(): Promise<void> {
  try {
    const res = await page.FOMSNotificationWrite!.fetch('/erp/api/notifications/read-all', { method: 'POST' });
    const data = await res.json() as { success?: boolean };
    if (!data.success) return;
    void loadNotificationBadge(true);
    void loadNotifications();
  } catch (e) {
    console.error('Mark all read error:', e);
  }
}

export function subscribeBadge(): void {
  const badge = page.FOMSNotificationBadge;
  if (typeof badge?.subscribe !== 'function') return;
  badge.subscribe('erp-dashboard-page-badge', renderNotificationBadge);
  badge.startPolling();
}

/** 목록 바깥을 누르면 닫는다. 종 단추가 없는 화면도 있다. */
export function onOutsideClick(e: MouseEvent): void {
  const panel = document.getElementById('notification-panel');
  if (!page.notificationPanelOpen || !panel) return;
  const target = e.target as Node;
  if (panel.contains(target) || document.getElementById('notification-btn')?.contains(target)) return;
  page.toggleNotificationPanel();
}
