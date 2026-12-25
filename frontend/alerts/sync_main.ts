/** 탭끼리 확인을 맞추고 놓친 알림을 되찾는 일의 시작 파일. 소켓을 여는 스크립트가 `window.FOMSAlertSync` 를 부른다. */
import { resync, shareAcks } from './sync';

type Page = Window & { FOMSAlertSync?: { resync: typeof resync } };

const onVisible = (): void => { if (document.visibilityState === 'visible') void resync('visible'); };
const onReady = (): void => { void resync('page-load'); };

const page = window as Page;
if (!page.FOMSAlertSync) {
  shareAcks();
  page.FOMSAlertSync = { resync };
  document.addEventListener('visibilitychange', onVisible);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', onReady, { once: true });
  else onReady();
}
