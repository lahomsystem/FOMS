// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 머리 줄과 알림 — wizard-alert-bridge. */

const RETRY_MS = 700;
const MAX_TRIES = 12;
let tries = 0;

function connect() {
  tries += 1;
  if (typeof window.io === 'undefined' || (!window.FOMSDrawingAlert && !window.FOMSUrgentAlert)) {
    if (tries < MAX_TRIES) {
      window.setTimeout(connect, RETRY_MS);
    } else if (window.FOMS_DEBUG) {
      console.warn('[wizard-alert] Socket.IO 또는 확인창 모듈을 못 찾았다 — 알림 없이 계속한다.');
    }
    return;
  }
  if (window.__wizardAlertSocket) return;

  let socket;
  try {
    socket = window.io({
      transports: ['websocket', 'polling'],
      reconnection: true,
      reconnectionAttempts: Infinity,
      reconnectionDelay: 1000,
      reconnectionDelayMax: 5000,
      timeout: 30000
    });
  } catch (e) {
    console.warn('[wizard-alert] 소켓 생성 실패:', e);
    return;
  }
  window.__wizardAlertSocket = socket;
  if (window.FOMSDrawingAlert) window.FOMSDrawingAlert.bindSocket(socket);
  if (window.FOMSUrgentAlert) window.FOMSUrgentAlert.bindSocket(socket);
  if (window.FOMS_DEBUG) {
    socket.on('connect', function () { console.log('[wizard-alert] 소켓 연결'); });
  }
}

export {};
