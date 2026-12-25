/** 알림 창의 시작 파일. 옛 스크립트가 이미 도는 문서에서는 아무것도 하지 않는다. */
import { openSheet, refreshIfOpen, repaintBadge, subscribeBadge, toggleSheet } from './panel';
import { onSheetClick } from './panel_actions';

type Page = Window & {
  __FOMS_MOBILE_NOTIF_BOUND?: boolean;
  FOMSNotificationCenter?: { refreshIfOpen: () => void; open: () => void };
};

function onBellClick(e: MouseEvent): void {
  if (!(e.target as Element | null)?.closest?.('[data-foms-notif-open]')) return;
  e.preventDefault();
  toggleSheet();
}

function start(page: Page): void {
  document.addEventListener('click', onBellClick);
  document.addEventListener('click', onSheetClick, true);
  subscribeBadge();
  repaintBadge();
  document.addEventListener('foms:main-content-swapped', repaintBadge);
  page.FOMSNotificationCenter = { refreshIfOpen, open: openSheet };
}

const page = window as Page;
if (!page.__FOMS_MOBILE_NOTIF_BOUND) {
  page.__FOMS_MOBILE_NOTIF_BOUND = true;
  start(page);
}
