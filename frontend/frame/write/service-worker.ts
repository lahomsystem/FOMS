/** 서비스 워커를 등록하고 지금 로그인한 사람을 알린다. */

import { page } from './device-types';

async function register(): Promise<ServiceWorkerRegistration | null> {
  try {
    // 서비스 워커를 막아 둔 브라우저는 등록이 됐다고 하면서 빈 값을 준다.
    const registration = await navigator.serviceWorker.register('/static/sw.js', { scope: '/' }) as ServiceWorkerRegistration | undefined;
    if (!registration) return null;
    // 이미 등록돼 있으면 옛 서비스 워커가 한동안 남으므로 새 파일이 있는지 바로 보게 한다.
    registration.update().catch(() => {
      // 새 파일을 못 봐도 등록은 그대로 쓴다.
    });
    return registration;
  } catch (error) {
    // 다음에 부르면 다시 해 보게 비운다.
    page.__fomsSwRegistrationPromise = null;
    console.warn('[foms-sync] service worker registration failed', error);
    return null;
  }
}

/** 한 탭에서 한 번만 등록한다. 설치 안내와 푸시 알림도 이것을 부른다. */
export function registerServiceWorker(): Promise<ServiceWorkerRegistration | null> {
  if (!('serviceWorker' in navigator)) return Promise.resolve(null);
  return page.__fomsSwRegistrationPromise ??= register();
}

/** 사람이 바뀌면 서비스 워커가 이 기기에 남은 앞사람의 자료를 지운다. 누구인지 모르는 화면에서는 알리지 않는다. */
export function tellSubject(): void {
  if (!('serviceWorker' in navigator)) return;
  const config = document.getElementById('foms-sw-config');
  if (!config) return;
  navigator.serviceWorker.controller?.postMessage({
    type: 'foms-subject',
    subject: config.getAttribute('data-foms-subject') || '',
  });
}
