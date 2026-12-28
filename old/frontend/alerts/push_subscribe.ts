/** 이 기기의 알림을 켜고 끄고, 시험 알림을 보낸다. */
import { toast } from '../shell/shared-scripts';
import { currentSubscription, detectBrowser, detectPlatform, getRegistration, pushSupported, urlBase64ToUint8Array } from './push_device';
import { refresh } from './push_state';
import { renderUnsupported, setBusy } from './push_steps';

type WithWrite = Window & { FOMSNotificationWrite?: { fetch?: (url: string, options: RequestInit) => Promise<Response> } };

interface WriteAnswer {
  success?: boolean;
  data?: { sent?: unknown; reason?: string } | null;
  error?: string;
}

const API = '/erp/api/notifications/push';
const VAPID_KEY_URL = `${API}/vapid-public-key`;
const SUBSCRIBE_URL = `${API}/subscribe`;
const TEST_URL = `${API}/test`;

let vapidKeyCache: string | null = null;

/** 알림 구독을 고친다. 받아들여지지 않으면 던진다. */
async function writeJson(url: string, method: 'POST' | 'DELETE', body: object): Promise<WriteAnswer> {
  const helper = (window as WithWrite).FOMSNotificationWrite;
  if (typeof helper?.fetch !== 'function') throw new Error('FOMSNotificationWrite unavailable');
  const res = await helper.fetch(url, {
    method,
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const data = await res.json() as WriteAnswer | null;
  if (!data?.success) throw new Error(data?.error || 'push write error');
  return data;
}

/** 구독할 때 쓰는 서버의 공개 열쇠. 받지 못하면 `null` 이고, 한 번 받으면 다시 묻지 않는다. */
async function fetchVapidKey(): Promise<string | null> {
  if (vapidKeyCache) return vapidKeyCache;
  try {
    const res = await fetch(VAPID_KEY_URL, { headers: { Accept: 'application/json' }, credentials: 'same-origin' });
    if (!res.ok) return null;
    const data = await res.json() as { success?: boolean; data?: { public_key?: string } | null } | null;
    if (!data?.success || !data.data?.public_key) return null;
    vapidKeyCache = data.data.public_key;
    return vapidKeyCache;
  } catch (err) {
    console.error('[foms-push] vapid key error', err);
    return null;
  }
}

export async function sendTestPush(btn: HTMLButtonElement): Promise<void> {
  btn.disabled = true;
  try {
    const result = (await writeJson(TEST_URL, 'POST', {})).data || {};
    toast(result.sent
      ? '시험 알림을 보냈어요. 잠시 뒤 휴대폰에 알림이 오는지 확인하세요.'
      : `시험 알림을 보내지 못했어요. (${result.reason || '알 수 없음'})`);
  } catch (err) {
    console.error('[foms-push] test push failed', err);
    toast('시험 알림을 보내지 못했어요. 알림을 다시 켜 보세요.');
  } finally {
    btn.disabled = false;
  }
}

/** 이 기기를 구독시키고 서버에 남긴다. */
async function subscribeDevice(): Promise<void> {
  const key = await fetchVapidKey();
  if (!key) throw new Error('vapid key unavailable');
  const reg = await getRegistration();
  if (!reg?.pushManager) throw new Error('service worker unavailable');
  const subscription = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: urlBase64ToUint8Array(key) });
  const { endpoint, keys = {} } = subscription.toJSON();
  await writeJson(SUBSCRIBE_URL, 'POST', {
    endpoint,
    keys: { p256dh: keys.p256dh, auth: keys.auth },
    platform: detectPlatform(),
    browser: detectBrowser(),
    permission_state: Notification.permission || 'granted',
  });
}

/** 허락을 받았으면 켜고 결과를 알린다. */
async function finishEnable(asking: Promise<NotificationPermission>): Promise<void> {
  try {
    if (await asking === 'granted') {
      await subscribeDevice();
      toast('기기 알림이 켜졌습니다.');
    } else {
      toast('알림 권한이 허용되지 않았습니다.');
      void refresh();
    }
  } catch (err) {
    console.error('[foms-push] enable failed', err);
    toast('기기 알림 설정에 실패했습니다.');
  }
  void refresh();
  setBusy(false);
}

/** 아이폰은 손가락으로 누른 그 순간에만 허락을 물을 수 있다. 허락을 묻기 전에 기다리는 일을 넣으면 안 된다. */
export function enable(): void {
  if (!pushSupported()) {
    renderUnsupported();
    return;
  }
  setBusy(true);
  void finishEnable(Notification.requestPermission());
}

export async function disable(): Promise<void> {
  setBusy(true);
  try {
    const subscription = await currentSubscription();
    if (subscription) {
      const { endpoint } = subscription;
      // 기기에서 못 지워도 서버에 남은 구독은 지운다.
      await subscription.unsubscribe().catch(() => true);
      await writeJson(SUBSCRIBE_URL, 'DELETE', { endpoint });
    }
    toast('기기 알림이 꺼졌습니다.');
  } catch (err) {
    console.error('[foms-push] disable failed', err);
    toast('기기 알림 해제에 실패했습니다.');
  }
  void refresh();
  setBusy(false);
}
