/** 창을 열어 두거나 다른 탭에 갔다 온 사이에 바뀐 것을 따라간다. */
import { refreshBoard, refreshIfStale } from './board';
import { onSwap } from './place';

interface AppSocket {
  on(name: string, listener: (note: { notification_type?: string }) => void): void;
}

/** 공용 머리가 만든 소켓. 화면이 뜬 뒤에 늦게 생기기도 한다. */
type WithSocket = Window & { __appSocket?: AppSocket };

/** 공용 머리의 종. 알림이 몇 건인지 바뀔 때마다 알려 준다. */
type WithBell = Window & { FOMSNotificationBadge?: { subscribe?: (name: string, listener: (count: number) => void) => void } };

/** 보류 창에서 저장했다. */
export const HOLD_SAVED = 'foms:hold-saved';
/** 시공비 화면에서 기사님 문의에 답했다. */
const PAY_ANSWERED = 'foms:pay-inquiry-answered';

const RETRY_MS = 1500;
const MOST_TRIES = 20;
/** 도면이 왔거나 도면 상태가 바뀌었다는 알림의 종류. AS 도면도 들어 있다. */
const ABOUT_DRAWING = /^(?:AS_)?DRAWING/;
/** 기사님이 시공비를 물었다는 알림의 종류. */
const PAY_ASKED = 'INSTALLER_PAY_INQUIRY';

function onNotification({ notification_type: type = '' }: { notification_type?: string }): void {
  if (ABOUT_DRAWING.test(type) || type === PAY_ASKED) void refreshBoard();
}

function listenToSocket(tries = 0): void {
  const socket = (window as WithSocket).__appSocket;
  if (socket) socket.on('erp_notification', onNotification);
  else if (tries < MOST_TRIES) window.setTimeout(() => listenToSocket(tries + 1), RETRY_MS);
}

/** AS 도면이 왔다는 알림은 소켓으로 오지 않으므로 종의 숫자가 늘면 새로 받는다. */
function listenToBell(): void {
  let calls = 0;
  let last = 0;
  (window as WithBell).FOMSNotificationBadge?.subscribe?.('my-tasks', (count) => {
    calls += 1;
    // 처음 두 번은 화면을 열 때의 숫자다.
    if (calls > 2 && count > last) void refreshBoard();
    last = count;
  });
}

export function followChanges(): void {
  listenToSocket();
  listenToBell();
  onSwap(refreshIfStale);
  [HOLD_SAVED, PAY_ANSWERED].forEach((name) => document.addEventListener(name, () => void refreshBoard()));
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') refreshIfStale();
  });
}
