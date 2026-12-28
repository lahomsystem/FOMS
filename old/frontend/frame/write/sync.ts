/** 끊긴 동안 누른 저장을 기기에 넣고 지우는 함수를 내놓고, 서비스 워커를 등록한다. 넣어 둔 것은 offline-queue 가 보낸다. */

import { offer } from '../../shell/hub';
import { currentSubject } from './device-db';
import { hold, isHeld } from './device-hold';
import { enqueueRequest, forget, isOfflineEnabled, notify, plainHeaders, queueWrite } from './device-queue';
import { inStoreSoon, keepDbOpen, mark, newest, readAll, remove, within } from './device-store';
import { page, type DeviceStore } from './device-types';
import { registerServiceWorker, tellSubject } from './service-worker';

const forOldScripts = { forOldScripts: true };

const tools: DeviceStore = {
  run: inStoreSoon, within, keepOpen: keepDbOpen, subject: currentSubject, plainHeaders, notify,
  all: readAll, remove, mark, newest, isHeld,
};

offer('fomsOfflineQueueWrite', queueWrite, forOldScripts);
offer('fomsOfflineEnabled', isOfflineEnabled, forOldScripts);
offer('fomsOfflineEnqueueRequest', enqueueRequest, forOldScripts);
offer('fomsOfflineForget', forget, forOldScripts);
offer('fomsOfflineHold', hold, forOldScripts);
// 먼저 실린 스크립트가 이 객체를 이미 쥐고 있을 수 있어 새로 만들지 않고 채워 넣는다.
offer('fomsOfflineStore', Object.assign(page.fomsOfflineStore ?? {}, tools), forOldScripts);
offer('fomsRegisterServiceWorker', registerServiceWorker, forOldScripts);

if (!page.__FOMS_SYNC_BOUND) {
  page.__FOMS_SYNC_BOUND = true;
  document.addEventListener('DOMContentLoaded', tellSubject);
  if ('serviceWorker' in navigator) navigator.serviceWorker.addEventListener('controllerchange', tellSubject);
  document.addEventListener('DOMContentLoaded', () => {
    if (document.querySelector("[data-erp-mobile-shell][data-offline-sw='true']")) void registerServiceWorker();
  });
}
