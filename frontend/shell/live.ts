/**
 * 창을 열어 둔 사이에 온 알림을 듣는다. 둘 다 그만 듣는 함수를 돌려준다.
 * 화면을 떠날 때 함께 그만두려면 `stopWhenRemoved(root, [onNotification(...), onBadge(...)])` 로 묶는다.
 */

import type { Stop } from './screen';

/** 소켓으로 온 알림. */
export interface Notification {
  notification_type?: string;
}

interface AppSocket {
  on(name: string, listener: (note: Notification) => void): void;
  off(name: string, listener: (note: Notification) => void): void;
}

/** 공용 머리가 만든 소켓. 화면이 뜬 뒤에 늦게 생기기도 한다. */
type WithSocket = Window & { __appSocket?: AppSocket };

/** 공용 머리의 종. 알림이 몇 건인지 바뀔 때마다 알려 준다. */
type WithBell = Window & { FOMSNotificationBadge?: { subscribe?: (key: symbol, listener: (count: number) => void) => Stop } };

const ARRIVED = 'erp_notification';
const RETRY_MS = 1500;
const MOST_TRIES = 20;

/** 소켓으로 알림이 올 때마다 부른다. 소켓이 아직 없으면 30초 동안 기다려 본다. */
export function onNotification(listener: (note: Notification) => void): Stop {
  let stop: Stop;
  const listen = (tries: number): void => {
    const socket = (window as WithSocket).__appSocket;
    if (socket) {
      socket.on(ARRIVED, listener);
      stop = () => socket.off(ARRIVED, listener);
      return;
    }
    const timer = tries < MOST_TRIES ? window.setTimeout(() => listen(tries + 1), RETRY_MS) : undefined;
    stop = () => window.clearTimeout(timer);
  };
  listen(0);
  return () => stop();
}

/** 종의 숫자가 늘 때마다 부른다. 소켓으로 오지 않는 알림도 있다. */
export function onBadge(listener: (count: number) => void): Stop {
  // 듣기 시작하면 종이 지금 숫자를 바로 알려 준다. 문서를 읽는 중이면 아직 0 이고, 그다음에 오는 것이 화면을 열 때의 숫자다.
  let toSkip = document.readyState === 'complete' ? 1 : 2;
  let last = 0;
  // 종은 이름이 같으면 먼저 듣던 쪽을 지우므로 겹칠 수 없는 이름을 쓴다.
  const stop = (window as WithBell).FOMSNotificationBadge?.subscribe?.(Symbol('bell'), (count) => {
    if (toSkip > 0) toSkip = count > 0 ? 0 : toSkip - 1;
    else if (count > last) listener(count);
    last = count;
  });
  return stop ?? (() => {});
}
