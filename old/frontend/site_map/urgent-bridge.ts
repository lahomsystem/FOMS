/** 긴급 알림을 지도 화면에 잇기. 이 화면은 공용 틀을 쓰지 않아 소켓을 따로 연다. */

interface Socket {
  on(event: string, listener: () => void): void;
  disconnect(): void;
}

type WithAlert = Window & {
  /** Socket.IO 가 거는 이름. */
  io?: (options: Record<string, unknown>) => Socket;
  /** 빨간 창(foms-urgent-alert.js). 알림을 보이고 놓친 것을 다시 묻는 일은 그쪽이 한다. */
  FOMSUrgentAlert?: { bindSocket(socket: Socket): void };
  FOMS_DEBUG?: unknown;
};

const RETRY_MS = 700;
const MAX_TRIES = 12;
let tries = 0;
let retry = 0;
let socket: Socket | null = null;

function connect(): void {
  const { io, FOMSUrgentAlert, FOMS_DEBUG } = window as WithAlert;
  tries += 1;
  if (typeof io === 'undefined' || !FOMSUrgentAlert) {
    if (tries < MAX_TRIES) {
      retry = window.setTimeout(connect, RETRY_MS);
    } else if (FOMS_DEBUG) {
      console.warn('[map-urgent] Socket.IO 또는 빨간 창 모듈을 못 찾았다 — 알림 없이 계속한다.');
    }
    return;
  }
  if (socket) return;

  try {
    socket = io({
      transports: ['websocket', 'polling'],
      reconnection: true,
      reconnectionAttempts: Infinity,
      reconnectionDelay: 1000,
      reconnectionDelayMax: 5000,
      timeout: 30000
    });
  } catch (e) {
    console.warn('[map-urgent] 소켓 생성 실패:', e);
    return;
  }
  FOMSUrgentAlert.bindSocket(socket);
  if (FOMS_DEBUG) {
    socket.on('connect', function () { console.log('[map-urgent] 소켓 연결'); });
  }
}

/** 소켓을 열어 빨간 창에 잇는다. 스크립트가 늦게 실리면 조금씩 기다리며 다시 해 본다. */
export function startUrgentAlerts(leaving: AbortSignal): void {
  leaving.addEventListener('abort', () => {
    window.clearTimeout(retry);
    socket?.disconnect();
  });
  connect();
}
