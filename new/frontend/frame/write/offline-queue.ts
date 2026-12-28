/**
 * 끊긴 동안 기기에 모아 둔 저장을 다시 이어지면 보낸다.
 *
 * 누른 차례대로 하나씩 보내고, 서버가 받았다고 답한 것만 지운다. 지금은 초안만 넣는다. 두 번 가면 두 건이 되는 저장은 넣지 않는다.
 */

import { offer } from '../../shell/hub';
import { device, isDeviceReady } from './device';
import { page, type SavedWrite } from './device-types';
import { flush, retryLater, tellSent } from './flush';

async function sendUnlessOpenElsewhere(key: string, waitMs: number, onElsewhere: () => void): Promise<void> {
  if (await device.isHeld(key)) onElsewhere();
  else await flush(key, Date.now() + waitMs);
}

/**
 * 화면을 열 때 부른다. key 하나를 `waitMs` 안에서 보내 보고, 이 화면이 맡은 뒤 남아 있는 사본을 준다.
 * 제때 못 읽었거나 다른 탭이 같은 것을 열어 두었으면 실패한다.
 */
async function sendKey(key: string, waitMs: number): Promise<SavedWrite | null> {
  let elsewhere = false;
  void device.keepOpen();
  try {
    await device.within(sendUnlessOpenElsewhere(key, waitMs, () => { elsewhere = true; }), waitMs);
  } catch {
    // 시간 안에 못 보냈다. 남은 사본을 화면에 준다.
  }
  page.fomsOfflineHold?.(key);
  if (elsewhere) throw new Error('open in another tab');
  return device.newest(key);
}

/** 화면을 다 그린 뒤 한가할 때 한 번 본다. */
function flushWhenIdle(): void {
  if (window.requestIdleCallback) window.requestIdleCallback(() => { void flush(); }, { timeout: 5000 });
  else setTimeout(() => { void flush(); }, 1500);
}

if (isDeviceReady && !page.__FOMS_OFFLINE_QUEUE_BOUND) {
  page.__FOMS_OFFLINE_QUEUE_BOUND = true;
  offer('fomsOfflineSendKey', sendKey, { forOldScripts: true });
  device.onAdded = retryLater;
  window.addEventListener('online', () => { void flush(); });
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState !== 'visible') return;
    tellSent();
    void flush();
  });
  document.addEventListener('DOMContentLoaded', flushWhenIdle);
}
