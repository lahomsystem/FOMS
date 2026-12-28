/** 이 기기와 브라우저가 휴대폰 알림을 받을 수 있는지 살핀다. */

type WithWorker = Window & { fomsRegisterServiceWorker?: () => Promise<ServiceWorkerRegistration | null> };

export function pushSupported(): boolean {
  return 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
}

/** 홈 화면에 더한 아이콘으로 열었는지. */
export function isStandalone(): boolean {
  try {
    return window.matchMedia('(display-mode: standalone)').matches
      || (navigator as Navigator & { standalone?: boolean }).standalone === true;
  } catch {
    return false;
  }
}

/** 아이폰과 아이패드의 사파리. 요즘 아이패드는 맥이라고 알려 와서 손가락으로 누르는 화면인지도 본다. */
export function isIosSafari(): boolean {
  const ua = navigator.userAgent || '';
  const isIos = /iPad|iPhone|iPod/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  return isIos && /WebKit/i.test(ua) && !/CriOS|FxiOS|EdgiOS/i.test(ua);
}

/** 서버에 남기는 기기 이름. */
export function detectPlatform(): string {
  const ua = navigator.userAgent || '';
  if (/Android/i.test(ua)) return 'android';
  if (/iPad|iPhone|iPod/.test(ua)) return 'ios';
  if (/Windows/i.test(ua)) return 'windows';
  if (/Macintosh|Mac OS X/i.test(ua)) return 'mac';
  return 'web';
}

/** 서버에 남기는 브라우저 이름. */
export function detectBrowser(): string {
  const ua = navigator.userAgent || '';
  if (/EdgiOS|Edg\//i.test(ua)) return 'edge';
  if (/CriOS|Chrome\//i.test(ua)) return 'chrome';
  if (/FxiOS|Firefox\//i.test(ua)) return 'firefox';
  if (/Safari\//i.test(ua)) return 'safari';
  return 'unknown';
}

/** 서버가 글자로 준 공개 열쇠를 브라우저가 받는 꼴로 바꾼다. */
export function urlBase64ToUint8Array(base64String: string): Uint8Array<ArrayBuffer> {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
  const rawData = window.atob(base64);
  const outputArray = new Uint8Array(rawData.length);
  for (let i = 0; i < rawData.length; i += 1) outputArray[i] = rawData.charCodeAt(i);
  return outputArray;
}

/** 서비스 워커 등록은 공용 스크립트(sync.js) 한 곳에서만 한다. */
export function getRegistration(): Promise<ServiceWorkerRegistration | null> {
  const register = (window as WithWorker).fomsRegisterServiceWorker;
  return typeof register === 'function' ? register() : Promise.resolve(null);
}

/** 이 기기에 남아 있는 구독. */
export async function currentSubscription(): Promise<PushSubscription | null> {
  const reg = await getRegistration();
  return reg?.pushManager ? reg.pushManager.getSubscription() : null;
}
