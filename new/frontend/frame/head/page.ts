/** 머리의 스크립트가 옛 스크립트와 함께 읽고 쓰는 window 의 자리. */

/** Socket.IO 가 만들어 주는 연결. 쓰는 것만 적는다. */
export interface AppSocket {
  id?: string;
  connected: boolean;
  connect?: () => void;
  on(name: string, listener: (data: never) => void): void;
  off(name: string, listener: (data: never) => void): void;
}

/** 서버가 알림과 함께 보내는 값. 나머지는 알림 창이 읽는다. */
export interface ErpNotice {
  urgent?: boolean;
}

export interface SocketHandlers {
  onConnect: () => void;
  onConnectError: (error: unknown) => void;
  onDisconnect: (reason: string) => void;
  onConnected: (data: unknown) => void;
  onErpNotification: (data?: ErpNotice | null) => void;
}

interface HeadPage {
  FOMS_DEBUG?: boolean;
  io?: (options: object) => AppSocket;
  getAppSocketOptions?: () => object;
  getAppSocket?: () => AppSocket | null;
  __appSocket?: AppSocket | null;
  globalSocket?: AppSocket;
  __globalSocketHandlers?: SocketHandlers;
  __globalSocketInitialized?: boolean;
  __appSocketReconnectScheduled?: boolean;

  FOMSNotificationBadge?: { refresh?: (options: { force: boolean; reason: string }) => void };
  FOMSNotificationCenter?: { refreshIfOpen?: () => void };
  FOMSAlertSync?: { resync?: (reason: string) => void };
  FOMSUrgentAlert?: { resync: (reason: string) => void; handle: (data: ErpNotice) => void };
  FOMSDrawingAlert?: { handle: (data: ErpNotice) => void };
  loadGlobalNotificationBadge?: (force: boolean) => void;
  loadNotificationBadge?: (force: boolean) => void;
  loadNotifications?: () => void;

  /** 첫 그림을 그리기 전에 머리의 줄 안 스크립트가 내놓는다. */
  fomsUiZoom?: () => number;
  fomsApplyFs?: (href?: string) => number;

  __FOMS_THEME_CLICK_BOUND?: boolean;
  __FOMS_THEME_OFFCANVAS_BOUND?: boolean;
  __FOMS_THEME_SWAP_BOUND?: boolean;
  __FOMS_THEME_VIEWPORT_BOUND?: boolean;
  __FOMS_DENSITY_TOGGLE_BOUND?: boolean;
}

export const page = window as unknown as HeadPage;
