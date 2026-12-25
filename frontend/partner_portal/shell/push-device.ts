/** 이 기기가 알림을 받을 수 있는지 보고, 받을 기기로 서버에 올리고 내린다. */
import { reasonText } from '../../shell/api';
import type { Envelope } from '../../shell/api';

const BASE = '/erp/api/notifications/push';

export const isIos = (): boolean => /iphone|ipad|ipod/i.test(navigator.userAgent);

/** 홈 화면에 추가한 앱으로 열었는지. 아이폰은 이때만 알림을 받는다. */
export function openedAsApp(): boolean {
  return window.matchMedia('(display-mode: standalone)').matches
    || (navigator as Navigator & { standalone?: boolean }).standalone === true;
}

export function supported(): boolean {
  return 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
}

// 알림 주소는 전용 머리글이 있는 저장만 받아서 바탕의 `postData` 를 쓰지 못한다.
async function write<T>(path: string, method: 'POST' | 'DELETE', payload: object): Promise<T | null | undefined> {
  const response = await fetch(BASE + path, {
    method,
    headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'X-FOMS-Notification-Write': '1' },
    credentials: 'same-origin',
    body: JSON.stringify(payload),
  });
  const body = await response.json().catch(() => null) as Envelope<T> | null;
  if (!response.ok || !body?.success) throw new Error(reasonText(body?.error) || `HTTP ${response.status}`);
  return body.data;
}

async function serverKey(): Promise<string | null> {
  const response = await fetch(`${BASE}/vapid-public-key`, { credentials: 'same-origin' });
  const body = response.ok ? await response.json() as Envelope<{ public_key?: string }> | null : null;
  return (body?.success && body.data?.public_key) || null;
}

/** 서버 열쇠는 주소에 쓰는 base64 로 온다. 브라우저는 바이트로 받는다. */
function toBytes(base64: string): Uint8Array<ArrayBuffer> {
  const padded = base64.padEnd(Math.ceil(base64.length / 4) * 4, '=').replace(/-/g, '+').replace(/_/g, '/');
  return Uint8Array.from(window.atob(padded), (letter) => letter.charCodeAt(0));
}

export async function currentSubscription(): Promise<PushSubscription | null> {
  if (!supported()) return null;
  const registration = await navigator.serviceWorker.getRegistration('/');
  return registration?.pushManager ? registration.pushManager.getSubscription() : null;
}

function platform(): string {
  if (isIos()) return 'ios';
  return /android/i.test(navigator.userAgent) ? 'android' : 'desktop';
}

export async function subscribe(): Promise<void> {
  const [key, registration] = await Promise.all([serverKey(), navigator.serviceWorker.register('/static/sw.js', { scope: '/' })]);
  if (!key) throw new Error('no key');
  const subscription = await registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: toBytes(key) });
  const { endpoint, keys = {} } = subscription.toJSON();
  await write('/subscribe', 'POST', { endpoint, keys, platform: platform(), browser: 'partner', permission_state: 'granted' });
}

/** 서버에서 못 내려도 이 기기에서는 끊는다. */
export async function unsubscribe(): Promise<void> {
  const subscription = await currentSubscription();
  if (!subscription) return;
  await write('/subscribe', 'DELETE', { endpoint: subscription.endpoint }).catch(() => null);
  await subscription.unsubscribe();
}

/** 이 사람의 기기로 시험 알림을 보낸다. 한 대라도 받았으면 참이다. */
export async function sendTest(): Promise<boolean> {
  const data = await write<{ sent?: number }>('/test', 'POST', {});
  return Boolean(data?.sent);
}
