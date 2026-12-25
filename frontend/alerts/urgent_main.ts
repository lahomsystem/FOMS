/**
 * 급한 알림 창의 시작 파일. 소리, 키, 창 차례로 건다.
 *
 * 소켓을 여는 스크립트와 생산 알람 스크립트가 `window` 에 건 이름으로 부르므로 이름과 함수를 바꾸면 안 된다.
 * 먼저 걸린 것이 있으면 두 번 듣지 않게 건드리지 않는다.
 */
import { bindSocket, dismiss, handle, openChannel, openFromPush, resync, show } from './urgent';
import { create } from './urgent_keytrap';
import { arm, onFloorWindowPress, onPageHide, onPress, sync, urgentSound, type UrgentSound } from './urgent_sound';
import type { UrgentItem } from './urgent_view';

const urgentAlert = {
  show, handle, bindSocket, openFromPush, dismiss,
  resync: (reason?: string): void => { void resync(reason); },
};

type Page = Window & {
  FOMSUrgentSound?: UrgentSound;
  FOMSUrgentKeyTrap?: { create: typeof create };
  FOMSUrgentAlert?: typeof urgentAlert;
  triggerUrgentBriefingAlert?: (data?: UrgentItem | null) => boolean;
};

function startSound(page: Page): void {
  if (page.FOMSUrgentSound) return;
  page.FOMSUrgentSound = urgentSound;
  document.addEventListener('click', onPress);
  document.addEventListener('keydown', onPress);
  document.addEventListener('shown.bs.modal', sync);
  page.addEventListener('click', onFloorWindowPress, true);
  page.addEventListener('pagehide', onPageHide);
  page.addEventListener('pageshow', arm);
  document.addEventListener('foms:erp-shell-fragment-swapped', arm);
  arm();
}

/** 기기 알림을 누르면 서비스 워커가 화면을 새로 읽지 않고 알려 온다. */
function listenToWorker(): void {
  try {
    navigator.serviceWorker?.addEventListener?.('message', ({ data }: MessageEvent<{ type?: string; notification_id?: number | string } | null>) => {
      if (data?.type === 'foms-urgent-open') openFromPush(data.notification_id);
    });
  } catch (e) {
    console.warn('[urgent-alert] 서비스 워커 메시지 연결 실패:', e);
  }
}

function startAlert(page: Page): void {
  if (page.FOMSUrgentAlert) return;
  openChannel();
  page.FOMSUrgentAlert = urgentAlert;
  page.triggerUrgentBriefingAlert = (data) => page.FOMSUrgentAlert!.show({ urgent: true, ...data });
  listenToWorker();
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') void resync('visible');
  });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => { void resync('load'); }, { once: true });
  else void resync('load');
}

const page = window as Page;
startSound(page);
page.FOMSUrgentKeyTrap ||= { create };
startAlert(page);
