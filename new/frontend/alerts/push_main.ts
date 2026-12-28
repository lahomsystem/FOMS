/**
 * 기기 알림을 켜고 끄는 단추의 시작 파일. 옛 스크립트가 이미 도는 문서에서는 아무것도 하지 않는다.
 *
 * 셸이 화면을 갈아 끼워도 단추가 움직이도록 누름은 문서에서 듣는다.
 */
import { refresh, refreshBadgeOnResume, subscribeAppBadge } from './push_state';
import { toggleGuide } from './push_steps';
import { disable, enable, sendTestPush } from './push_subscribe';

type Page = Window & { __FOMS_MOBILE_PUSH_BOUND?: boolean };

/** 켜고 끄는 단추. */
function onToggle(btn: HTMLButtonElement): void {
  if (btn.disabled) return;
  const action = btn.getAttribute('data-foms-push-toggle');
  if (action === 'enable') enable();
  else if (action === 'disable') void disable();
}

function onTest(btn: HTMLButtonElement): void {
  if (!btn.disabled) void sendTestPush(btn);
}

const BUTTONS: [string, (btn: HTMLButtonElement) => void][] = [
  ['[data-foms-push-toggle]', onToggle],
  ['[data-foms-push-test]', onTest],
  ['[data-foms-push-guide-toggle]', toggleGuide],
];

function onClick(e: MouseEvent): void {
  const target = e.target as Element | null;
  if (!target?.closest) return;
  for (const [selector, press] of BUTTONS) {
    const btn = target.closest<HTMLButtonElement>(selector);
    if (btn) {
      e.preventDefault();
      press(btn);
      return;
    }
  }
  // 종을 눌러 알림 창을 열 때마다 지금 상태로 다시 그린다.
  if (target.closest('[data-foms-notif-open]')) void refresh();
}

/** 휴대폰 설정에서 알림을 켜고 돌아오면 새로 고치지 않아도 단추가 바뀌게 한다. */
function onVisible(): void {
  if (document.visibilityState !== 'visible') return;
  refreshBadgeOnResume();
  if (window.Notification && Notification.permission !== 'denied') void refresh();
}

function init(): void {
  subscribeAppBadge();
  void refresh();
}

const page = window as Page;
if (!page.__FOMS_MOBILE_PUSH_BOUND) {
  page.__FOMS_MOBILE_PUSH_BOUND = true;
  document.addEventListener('click', onClick);
  document.addEventListener('visibilitychange', onVisible);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
}
