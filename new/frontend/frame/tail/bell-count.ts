/** 읽지 않은 알림 수. 서버에 묻는 일은 여기 한 곳에서만 하고, 숫자를 보여 주는 화면들은 여기에 이름을 걸어 두고 받는다. */

import { ask, offer } from '../../shell/hub';
import { isSignedIn } from './signed-in';

type Listener = (count: number) => void;

interface Bell {
  refresh(options?: { force?: boolean }): Promise<number>;
  subscribe(key: string, callback: Listener): () => void;
  startPolling(): void;
  getCount(): number;
}

const POLL_INTERVAL_MS = 60000;
const MIN_REFRESH_MS = 5000;

const subscribers = new Map<string, Listener>();
let count = 0;
let inFlight: Promise<number> | null = null;
let lastResolvedAt = 0;
let started = false;

/** 한 화면이 받다가 오류를 내도 다른 화면은 숫자를 받아야 한다. */
function emit(): void {
  subscribers.forEach((callback) => {
    try {
      callback(count);
    } catch (err) {
      console.error('Notification badge subscriber error:', err);
    }
  });
}

function normalizeCount(value: unknown): number {
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : 0;
}

/** 로그인이 풀리면 JSON 대신 로그인 화면이 온다. 그럴 때와 오류가 났을 때는 앞 숫자를 그대로 둔다. */
async function fetchCount(): Promise<number> {
  try {
    const res = await fetch('/erp/api/notifications/badge', { headers: { Accept: 'application/json' } });
    if (!res.ok || !(res.headers.get('content-type') || '').includes('application/json')) return count;
    const data = await res.json() as { count?: unknown };
    count = normalizeCount(data.count);
    lastResolvedAt = Date.now();
    emit();
  } catch (err) {
    console.error('Notification badge error:', err);
  }
  return count;
}

async function refresh({ force = false }: { force?: boolean } = {}): Promise<number> {
  if (!isSignedIn()) {
    count = 0;
    emit();
    return count;
  }
  if (inFlight) return inFlight;
  if (!force && lastResolvedAt && Date.now() - lastResolvedAt < MIN_REFRESH_MS) {
    emit();
    return count;
  }
  inFlight = fetchCount().finally(() => { inFlight = null; });
  return inFlight;
}

function subscribe(key: string, callback: Listener): () => void {
  if (!key || typeof callback !== 'function') return () => undefined;
  subscribers.set(key, callback);
  callback(count);
  return () => { subscribers.delete(key); };
}

function startPolling(): void {
  if (started || !isSignedIn()) return;
  started = true;
  void refresh({ force: true });
  window.setInterval(() => { void refresh(); }, POLL_INTERVAL_MS);
}

function renderGlobalNotificationBadge(unread: number): void {
  const badge = document.getElementById('global-notification-badge');
  const icon = document.getElementById('global-notification-icon');
  if (!badge || !icon) return;
  const some = unread > 0;
  if (some) badge.textContent = unread > 99 ? '99+' : String(unread);
  else icon.style.color = '#6c757d';
  badge.style.display = some ? 'block' : 'none';
  badge.hidden = !some;
  icon.classList.toggle('bell-active', some);
}

const NAME = 'FOMSNotificationBadge';

export const bell = (): Bell | null => ask<Bell>(NAME);

if (!bell()) offer<Bell>(NAME, { refresh, subscribe, startPolling, getCount: () => count }, { forOldScripts: true });

document.addEventListener('DOMContentLoaded', () => {
  if (!isSignedIn()) return;
  bell()?.subscribe('layout-global-badge', renderGlobalNotificationBadge);
  bell()?.startPolling();
});
