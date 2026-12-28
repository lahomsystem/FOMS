/** 화면을 언제 받았는지와 인터넷이 끊겼는지를 머리 줄에 보인다. */

import { ask, offer } from '../../shell/hub';
import { stopWhenRemoved } from '../../shell/screen';
import { root } from '../lib/home';
import { T } from '../lib/words';

const MINUTE = 60_000;
const STALE_MINUTES = 10;

/** 도면 카드를 마지막으로 받은 때. 다른 탭으로 옮겨도 이어 쓰도록 화면 밖에 둔다. */
const SYNCED_AT = 'FomsProdSyncedAt';

/** 사파리 14 에는 timeOrigin 이 없다. */
const openedAt = window.performance.timeOrigin || Date.now();

/** 셸이 끼운 화면이면 셸이 본문에 적어 둔 때, 아니면 문서를 연 때다. 그 뒤에 도면 카드를 받았으면 그때다. */
function receivedAt(): number {
  const main = document.getElementById('main-content');
  const checked = main?.contains(root) ? Number(main.getAttribute('data-foms-shell-checked-at')) : 0;
  return Math.max(checked > 0 ? checked : openedAt, ask<number>(SYNCED_AT) ?? 0);
}

const twoDigits = (value: number): string => String(value).padStart(2, '0');

function receivedText(minutes: number, clock: string): string {
  if (!navigator.onLine) return clock;
  return minutes < 1 ? T('방금 받음') : T('{n}분 전에 받음', { n: minutes });
}

function showReceived(): void {
  const label = root.querySelector('[data-foms-home-sync]');
  if (!label || !root.isConnected) return;
  const at = receivedAt();
  const minutes = Math.max(0, Math.floor((Date.now() - at) / MINUTE));
  const time = new Date(at);
  const clock = `${twoDigits(time.getHours())}:${twoDigits(time.getMinutes())}`;
  label.textContent = receivedText(minutes, clock);
  label.classList.toggle('is-stale', minutes >= STALE_MINUTES);
  const offlineClock = root.querySelector('[data-foms-home-sync-at]');
  if (offlineClock) offlineClock.textContent = clock;
}

function showConnection(): void {
  root.classList.toggle('is-offline', !navigator.onLine);
  showReceived();
}

function cardsReceived(): void {
  offer(SYNCED_AT, Date.now());
  showReceived();
}

export function startReceived(): void {
  showConnection();
  window.addEventListener('online', showConnection);
  window.addEventListener('offline', showConnection);
  const timer = window.setInterval(showReceived, MINUTE);
  document.addEventListener('foms:shell-fragment-checked', showReceived);
  document.addEventListener('foms:prod-parts-synced', cardsReceived);
  stopWhenRemoved(root, [
    () => window.removeEventListener('online', showConnection),
    () => window.removeEventListener('offline', showConnection),
    () => window.clearInterval(timer),
    () => document.removeEventListener('foms:shell-fragment-checked', showReceived),
    () => document.removeEventListener('foms:prod-parts-synced', cardsReceived),
  ]);
}
