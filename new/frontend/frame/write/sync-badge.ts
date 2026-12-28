/** 머리글의 표시. 남은 저장이 없으면 숨고, 있으면 '대기 N건', 보내다 실패했으면 '전송 실패' 를 보인다. */

import { page } from './device-types';
import { pendingCount } from './pending-count';

const WARN = 'foms-sync-badge--warn';
const DANGER = 'foms-sync-badge--danger';

let lastFailed = false;

function textFor(count: number): string {
  if (!count) return '';
  return lastFailed ? '전송 실패' : `대기 ${count}건`;
}

function paint(count: number): void {
  if (!count) lastFailed = false;
  document.querySelectorAll<HTMLElement>('[data-foms-sync-badge]').forEach((badge) => {
    badge.hidden = !count;
    badge.textContent = textFor(count);
    badge.classList.toggle(DANGER, count > 0 && lastFailed);
    badge.classList.toggle(WARN, count > 0 && !lastFailed);
  });
}

async function refresh(): Promise<void> {
  paint(await pendingCount());
}

/** 떠나온 화면이 보낸 저장은 답이 올 때까지 기기에도 남는다. 보내는 스크립트가 있으면 보내 본 뒤 알려 주므로 그때 센다. */
function refreshUnlessSending(): void {
  if (navigator.onLine === false || !page.__FOMS_OFFLINE_QUEUE_BOUND) void refresh();
}

function onSyncChanged(event: Event): void {
  const detail = (event as CustomEvent<{ failed?: boolean; source?: string } | null>).detail;
  if (detail?.failed) lastFailed = true;
  else if (detail?.source === 'enqueue') lastFailed = false;
  void refresh();
}

export function watchBadge(): void {
  window.addEventListener('foms:sync-changed', onSyncChanged);
  window.addEventListener('online', refreshUnlessSending);
  window.addEventListener('offline', refresh);
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) refreshUnlessSending();
  });
  document.addEventListener('DOMContentLoaded', refreshUnlessSending);
  // 문서를 다 읽은 뒤에 실렸으면 바로 한 번 맞춘다.
  if (document.readyState === 'complete') refreshUnlessSending();
}
