/** 어느 화면에서나 알림을 바로 받도록 서버와 실시간 연결을 하나만 연다. 다른 화면도 이 연결을 함께 쓴다. */
import { offer } from '../../shell/hub';
import { page, type AppSocket } from './page';
import { bindHandlers, debug } from './socket-events';

interface SocketConfig {
  forcePolling?: boolean;
  allowPollingFallback?: boolean;
}

const LOADER_ID = 'global-socketio-loader';
const DEFAULT_CONFIG: SocketConfig = { forcePolling: false, allowPollingFallback: true };

function readConfig(): SocketConfig {
  const written = document.getElementById('socket-config');
  if (!written) return DEFAULT_CONFIG;
  try {
    return JSON.parse(written.textContent ?? '') as SocketConfig;
  } catch {
    return DEFAULT_CONFIG;
  }
}

function makeOptions({ forcePolling, allowPollingFallback }: SocketConfig): object {
  const fallback = !!allowPollingFallback;
  const options = {
    transports: fallback ? ['websocket', 'polling'] : ['websocket'],
    upgrade: fallback,
    rememberUpgrade: true,
    reconnection: true,
    reconnectionAttempts: Infinity,
    reconnectionDelay: 1000,
    reconnectionDelayMax: 5000,
    timeout: 30000,
  };
  return forcePolling ? { ...options, transports: ['polling'], upgrade: false } : options;
}

/** 열어 둔 연결을 돌려준다. 없으면 연다. */
function openSocket(): AppSocket | null {
  if (page.__appSocket) return page.__appSocket;
  if (!page.io) return null;
  page.__appSocket = page.io(page.getAppSocketOptions!());
  return page.__appSocket;
}

/** Socket.IO 파일이 실리기를 기다린다. */
function waitForLoader(): void {
  const loader = document.getElementById(LOADER_ID);
  if (!loader) {
    console.error('[Global Socket.IO] ❌ Socket.IO loader를 찾을 수 없습니다.');
    return;
  }
  if (loader.dataset.fomsSocketLoadBound === '1') return;
  loader.dataset.fomsSocketLoadBound = '1';
  let told = false;
  const tellFailed = (): void => {
    if (!told) console.error('[Global Socket.IO] ❌ Socket.IO 스크립트 로드 실패');
    told = true;
  };
  loader.addEventListener('load', initGlobalSocketIO, { once: true });
  loader.addEventListener('error', tellFailed, { once: true });
  // 이 스크립트는 Socket.IO 파일의 다음 차례라, 파일을 못 받았다는 이벤트는 벌써 지나갔을 수 있다.
  document.addEventListener('DOMContentLoaded', () => { if (!page.io) tellFailed(); }, { once: true });
  debug('log', '[Global Socket.IO] defer 로드 대기 중');
}

function initGlobalSocketIO(): void {
  if (!page.io) {
    waitForLoader();
    return;
  }
  if (page.__globalSocketInitialized) return;
  debug('log', '[Global Socket.IO] 초기화 시작');
  debug('log', '[Global Socket.IO] current_user 존재:', true);
  debug('log', '[Global Socket.IO] io 객체 존재:', true);

  const config = readConfig();
  if (!page.getAppSocketOptions) offer('getAppSocketOptions', () => makeOptions(config), { forOldScripts: true });
  if (!page.getAppSocket) offer('getAppSocket', openSocket, { forOldScripts: true });

  debug('log', '[Global Socket.IO] Socket.IO 인스턴스 생성 중...');
  const socket = page.getAppSocket!();
  if (!socket) {
    console.error('[Global Socket.IO] ❌ Socket.IO 인스턴스 생성 실패');
    return;
  }
  page.__globalSocketInitialized = true;
  bindHandlers(socket);
  page.globalSocket = socket;
  page.__appSocket = socket;
  debug('log', '[Global Socket.IO] ✅ 전역 Socket.IO 초기화 완료');
}

initGlobalSocketIO();
