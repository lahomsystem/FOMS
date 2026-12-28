/** 이 기기의 알림이 켜져 있는지 묻고, 앱 아이콘의 숫자를 맞춘다. */
import { currentSubscription, isIosSafari, isStandalone, pushSupported } from './push_device';
import { applySteps, ctaEl, hideCta, renderDenied, renderDisable, renderEnable, renderUnsupported } from './push_steps';

interface DeviceState {
  web_push_enabled?: boolean;
  vapid_configured?: boolean;
  subscription_active?: boolean;
}

type Page = Window & {
  FOMSNotificationBadge?: {
    refresh?: (options: { force: boolean; reason: string }) => unknown;
    subscribe?: (name: string, listener: (count: number) => void) => unknown;
  };
};

/** 크롬 80 과 사파리 14 에는 앱 아이콘 숫자가 없다. */
type WithAppBadge = { setAppBadge?: (count: number) => unknown; clearAppBadge?: () => unknown };

const MOBILE_STATE_URL = '/erp/api/notifications/mobile-state';
/** 앱을 자꾸 오가도 이 시간 안에는 숫자를 다시 묻지 않는다. */
const RESUME_BADGE_MIN_MS = 10000;

let lastResumeBadgeAt = 0;

/** 잠금 화면에서 알림을 지우고 돌아오면 아이콘의 숫자가 실제와 어긋나 있어서 다시 묻는다. */
export function refreshBadgeOnResume(): void {
  const now = Date.now();
  if (now - lastResumeBadgeAt < RESUME_BADGE_MIN_MS) return;
  lastResumeBadgeAt = now;
  try {
    (window as Page).FOMSNotificationBadge?.refresh?.({ force: true, reason: 'app-resume' });
  } catch {
    // 숫자를 못 맞춰도 알림을 켜고 끄는 일은 이어 간다.
  }
}

/** 서버에 남은 구독과 이 기기의 구독이 둘 다 있어야 켜진 것이다. */
async function showToggle(serverActive: boolean | undefined): Promise<void> {
  let active = false;
  try {
    const localSub = await currentSubscription();
    active = !!(serverActive && localSub);
  } catch (err) {
    console.error('[foms-push] subscription reconcile error', err);
  }
  applySteps(active ? 'test' : 'allow');
  if (active) renderDisable();
  else renderEnable();
}

function applyState(data: DeviceState): void {
  const el = ctaEl();
  if (!el) return;
  if (!data.web_push_enabled || !data.vapid_configured) {
    hideCta();
    applySteps(null);
    return;
  }
  el.hidden = false;
  if (!pushSupported()) {
    applySteps(isIosSafari() && !isStandalone() ? 'install' : null);
    renderUnsupported();
    return;
  }
  if (Notification.permission === 'denied') {
    applySteps('allow');
    renderDenied();
    return;
  }
  void showToggle(data.subscription_active);
}

/** 서버에 상태를 묻고 단추와 안내를 다시 그린다. */
export async function refresh(): Promise<void> {
  if (!ctaEl()) return;
  try {
    const res = await fetch(MOBILE_STATE_URL, { headers: { Accept: 'application/json' }, credentials: 'same-origin' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json() as { success?: boolean; data?: DeviceState | null } | null;
    if (!data?.success) throw new Error('mobile-state error');
    applyState(data.data || {});
  } catch (err) {
    console.error('[foms-push] mobile-state error', err);
    hideCta();
    applySteps(null);
  }
}

function updateAppBadge(count: number): void {
  try {
    const n = Number(count);
    const device = navigator as WithAppBadge;
    if (!('setAppBadge' in device)) return;
    if (Number.isFinite(n) && n > 0) device.setAppBadge!(n);
    else if ('clearAppBadge' in device) device.clearAppBadge!();
  } catch {
    // 아이콘에 숫자를 못 붙이는 기기가 있다.
  }
}

export function subscribeAppBadge(): void {
  try {
    (window as Page).FOMSNotificationBadge?.subscribe?.('app-icon-badge', updateAppBadge);
  } catch {
    // 아이콘 숫자가 없어도 알림을 켜고 끄는 일은 이어 간다.
  }
}
