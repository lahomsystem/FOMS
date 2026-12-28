/** 실시간 연결에서 온 소식을 종과 알림 창에 전하고, 끊기면 다시 잇는다. */
import { page, type AppSocket, type SocketHandlers } from './page';

const RECONNECT_MS = 2000;
/** 이쪽이나 서버가 일부러 끊은 것이 아니라서 다시 이어야 하는 까닭. */
const LOST = ['transport close', 'transport error', 'ping timeout'];

/** 개발할 때만 남기는 기록. */
export function debug(level: 'log' | 'warn', ...words: unknown[]): void {
  if (page.FOMS_DEBUG) console[level](...words);
}

/** 끊긴 연결을 잠시 뒤에 다시 잇는다. 이미 기다리는 중이면 겹쳐 걸지 않는다. */
function clearSocketAndScheduleReconnect(socketRef?: AppSocket | null): void {
  if (page.__appSocketReconnectScheduled) return;
  debug('warn', `[Global Socket.IO] 연결이 끊어졌습니다. ${RECONNECT_MS / 1000}초 후 새 연결을 시도합니다.`);
  page.__appSocketReconnectScheduled = true;
  setTimeout(() => {
    page.__appSocketReconnectScheduled = false;
    const socket = page.__appSocket || socketRef;
    if (!socket || socket.connected || typeof socket.connect !== 'function') return;
    try { socket.connect(); } catch { /* 못 이으면 연결 오류가 다시 와서 또 시도한다 */ }
  }, RECONNECT_MS);
}

function refreshBadge(force: boolean, reason: string): void {
  if (typeof page.FOMSNotificationBadge?.refresh === 'function') {
    page.FOMSNotificationBadge.refresh({ force, reason });
    return;
  }
  if (typeof page.loadGlobalNotificationBadge === 'function') page.loadGlobalNotificationBadge(force);
  if (typeof page.loadNotificationBadge === 'function') page.loadNotificationBadge(force);
}

/** 종의 숫자와 펼쳐 둔 알림 목록을 새로 읽는다. */
function refreshErpNotificationUI(force: boolean, reason: string): void {
  refreshBadge(force, reason);
  if (typeof page.FOMSNotificationCenter?.refreshIfOpen === 'function') page.FOMSNotificationCenter.refreshIfOpen();
  const panel = document.getElementById('global-notification-panel');
  if (panel?.style.display === 'block' && typeof page.loadNotifications === 'function') page.loadNotifications();
}

function makeHandlers(socket: AppSocket): SocketHandlers {
  return {
    onConnect() {
      debug('log', '[Global Socket.IO] ✅ 연결 성공');
      debug('log', '[Global Socket.IO] Socket ID:', socket.id);
      debug('log', '[Global Socket.IO] 연결 상태:', socket.connected);
      refreshErpNotificationUI(false, 'socket-connect');
      if (typeof page.FOMSAlertSync?.resync === 'function') page.FOMSAlertSync.resync('socket-connect');
      page.FOMSUrgentAlert?.resync('socket-connect');
    },
    onConnectError(error) {
      console.error('[Global Socket.IO] ❌ 연결 오류:', error);
      console.error('[Global Socket.IO] 오류 상세:', JSON.stringify(error, null, 2));
      clearSocketAndScheduleReconnect(page.__appSocket);
    },
    onDisconnect(reason) {
      debug('warn', '[Global Socket.IO] ⚠️ 연결 해제:', reason);
      if (LOST.includes(reason)) clearSocketAndScheduleReconnect(socket);
    },
    onConnected(data) {
      debug('log', '[Global Socket.IO] 서버 연결 확인:', data);
    },
    onErpNotification(data) {
      debug('log', '[Global Socket.IO] ERP 알림 수신:', data);
      refreshErpNotificationUI(true, 'erp-notification');
      if (!data) return;
      // 급한 알림은 화면을 덮는 빨간 창이, 나머지는 도면 알림 창이 맡는다. 어떤 창으로 보일지는 서버가 보낸 값으로 정한다.
      if (data.urgent && page.FOMSUrgentAlert) page.FOMSUrgentAlert.handle(data);
      else page.FOMSDrawingAlert?.handle(data);
    },
  };
}

/** 연결에 듣기를 단다. 이미 만들어 둔 것이 있으면 그것을 떼었다 다시 달아 두 번 울리지 않게 한다. */
export function bindHandlers(socket: AppSocket): void {
  const handlers = page.__globalSocketHandlers || makeHandlers(socket);
  page.__globalSocketHandlers = handlers;
  const heard = [
    ['connect', handlers.onConnect],
    ['connect_error', handlers.onConnectError],
    ['disconnect', handlers.onDisconnect],
    ['connected', handlers.onConnected],
    ['erp_notification', handlers.onErpNotification],
  ] as const;
  for (const [name, listener] of heard) socket.off(name, listener);
  for (const [name, listener] of heard) socket.on(name, listener);
}
