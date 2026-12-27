/**
 * 마법사에 수정 요청 창과 긴급 알림 창을 잇는다.
 * 마법사는 공용 머리를 물려받지 않는 문서라 알림 소켓이 없다. 여기서 소켓을 열어 창들에 건네기만 하고, 무엇을 띄울지는 창들이 정한다.
 */
import { ask } from '../../shell/hub';

interface AlertSocket { on(name: string, listener: () => void): unknown }
type OpenSocket = (options: Record<string, unknown>) => AlertSocket;
interface AlertDialogs { bindSocket(socket: AlertSocket): void }

const RETRY_MS = 700;
const MAX_TRIES = 12;
let tries = 0;

function dialogs(): AlertDialogs[] {
  return ['FOMSDrawingAlert', 'FOMSUrgentAlert'].map(function (name) { return ask<AlertDialogs>(name); }).filter(function (one) { return one !== null; });
}

function isDebugging(): boolean { return !!ask<unknown>('FOMS_DEBUG'); }

function openSocket(io: OpenSocket): AlertSocket | null {
  try {
    return io({
      transports: ['websocket', 'polling'],
      reconnection: true,
      reconnectionAttempts: Infinity,
      reconnectionDelay: 1000,
      reconnectionDelayMax: 5000,
      timeout: 30000
    });
  } catch (e) {
    console.warn('[wizard-alert] 소켓 생성 실패:', e);
    return null;
  }
}

/** 소켓을 열어 알림 창에 건넨다. 필요한 스크립트가 늦게 실리면 8초쯤 기다려 본다. */
export function connect(): void {
  tries += 1;
  const io = ask<OpenSocket>('io'), waiting = dialogs();
  if (!io || !waiting.length) {
    if (tries < MAX_TRIES) {
      window.setTimeout(connect, RETRY_MS);
    } else if (isDebugging()) {
      console.warn('[wizard-alert] Socket.IO 또는 확인창 모듈을 못 찾았다 — 알림 없이 계속한다.');
    }
    return;
  }
  const socket = openSocket(io);
  if (!socket) { return; }
  waiting.forEach(function (one) { one.bindSocket(socket); });
  if (isDebugging()) {
    socket.on('connect', function () { console.log('[wizard-alert] 소켓 연결'); });
  }
}
