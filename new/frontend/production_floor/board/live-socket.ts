/** 도면이 바뀐 주문을 서버가 소켓으로 알려 주면 듣는다. 못 들어도 30초마다 받는 것으로 맞춰진다. */

import type { Stop } from '../../shell/screen';

interface FloorSocket {
  connected?: boolean;
  on: (name: string, listener: (message?: { order_id?: unknown } | null) => void) => void;
  off: FloorSocket['on'];
  emit: (name: string) => void;
}

/** 공용 머리가 만드는 소켓. 화면이 뜬 뒤에 늦게 생기기도 한다. */
type WithSocket = Window & { getAppSocket?: () => FloorSocket | null; __appSocket?: FloorSocket };

const JOIN = 'join_production_floor';
const CHANGED = 'production_drawing_changed';
const WAIT_MS = 1000;
const MOST_TRIES = 40;

function findSocket(): FloorSocket | null {
  const page = window as WithSocket;
  const socket = typeof page.getAppSocket === 'function' ? page.getAppSocket() : page.__appSocket;
  return typeof socket?.on === 'function' ? socket : null;
}

function listen(socket: FloorSocket, changed: (orderId: string) => void): Stop {
  const join = (): void => {
    try {
      socket.emit(JOIN);
    } catch {
      // 방에 못 들어가도 30초마다 받는 것으로 맞춰진다.
    }
  };
  const onChanged: Parameters<FloorSocket['on']>[1] = (message) => {
    const orderId = Number(message?.order_id);
    if (orderId > 0) changed(String(orderId));
  };
  // 연결이 끊겼다가 이어지면 방에 다시 들어가야 한다.
  socket.on('connect', join);
  socket.on(CHANGED, onChanged);
  if (socket.connected) join();
  return () => {
    socket.off('connect', join);
    socket.off(CHANGED, onChanged);
  };
}

/** 소켓이 아직 없으면 40초 동안 기다려 본다. 방에서는 나가지 않고 듣기만 그만둔다. */
export function onDrawingChanged(changed: (orderId: string) => void): Stop {
  let stop: Stop;
  const look = (tries: number): void => {
    const socket = findSocket();
    if (socket) {
      stop = listen(socket, changed);
      return;
    }
    const timer = tries < MOST_TRIES ? window.setTimeout(() => look(tries + 1), WAIT_MS) : undefined;
    stop = () => window.clearTimeout(timer);
  };
  look(0);
  return () => stop();
}
