/** 알림 보내기 화면의 시작 파일. 위쪽 보내기 칸과 아래쪽 휴대폰 알림 표를 켠다. */
import { startSend } from './send';
import { loadStatus, onReloadClick } from './send_status';

type Page = Window & { __FOMS_PUSH_STATUS_TABLE_BOUND?: boolean };

function startStatus(page: Page): void {
  if (page.__FOMS_PUSH_STATUS_TABLE_BOUND) return;
  page.__FOMS_PUSH_STATUS_TABLE_BOUND = true;
  document.addEventListener('click', onReloadClick);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => { void loadStatus(); });
  else void loadStatus();
}

startSend();
startStatus(window);
