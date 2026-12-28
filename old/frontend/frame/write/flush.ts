/** 넣어 둔 저장을 언제 보낼지. 탭이 여럿이어도 잠금을 잡은 한 탭만 보낸다. */

import { device } from './device';
import { page } from './device-types';
import { drain, type Drained } from './drain';

const RETRY_MS = 60 * 1000;
const FLUSH_LOCK = 'foms-offline-flush';

let running: Promise<Drained> | null = null;
let askedAgain = false;
let retryTimer: number | undefined;
let sentCount = 0;

const isVisible = (): boolean => document.visibilityState === 'visible';

/** 잘 보낸 것은 잠깐 뜨는 글로만 알린다. 안 보이는 탭이면 다시 볼 때까지 미룬다. */
export function tellSent(): void {
  if (!sentCount || !isVisible()) return;
  const text = `인터넷이 끊긴 동안 적은 내용 ${sentCount}건을 저장했습니다.`;
  sentCount = 0;
  page.fomsShowToast?.(text);
}

export function retryLater(): void {
  retryTimer ??= window.setTimeout(() => {
    retryTimer = undefined;
    if (isVisible()) void flush();
  }, RETRY_MS);
}

/** key 하나만 보낼 때는 다른 탭이 끝나기를 기다리고, 모두 보낼 때는 다른 탭이 보내는 중이면 맡긴다. */
async function drainAlone(only: string | undefined, deadline: number): Promise<Drained> {
  const work = (lock?: Lock | null): Drained | Promise<Drained> => (
    lock === null ? { failed: false, left: 1 } : drain(only, deadline, () => { sentCount += 1; }));
  try {
    return await (navigator.locks ? navigator.locks.request(FLUSH_LOCK, only ? {} : { ifAvailable: true }, work) : work());
  } catch (error) {
    console.warn('[foms-sync] flush failed', error);
    return { failed: true, left: 1 };
  }
}

async function run(only: string | undefined, deadline: number): Promise<Drained> {
  const result = await drainAlone(only, deadline);
  running = null;
  if (only) page.fomsOfflineHold?.(only);
  if (result.left) retryLater();
  tellSent();
  device.notify(result.failed);
  // 보내는 사이에 다시 이어졌으면 앞의 끊김에 걸려 남은 것이 있을 수 있어 한 번 더 본다.
  if (askedAgain) {
    askedAgain = false;
    void flush();
  }
  return result;
}

export async function flush(only?: string, deadline = Infinity): Promise<Drained> {
  if (!navigator.onLine) retryLater();
  if (!navigator.onLine || !device.subject() || !('indexedDB' in window)) return { failed: false, left: 1 };
  if (!running) return running = run(only, deadline);
  if (!only) {
    askedAgain = true;
    return running;
  }
  await running;
  return flush(only, deadline);
}
