/**
 * 새 수정 요청이 오면 다시 받아 와서 서랍을 연다.
 *
 * 알림 창과 소리는 공용 머리가 낸다. 신호를 놓쳤을 때를 위해 소켓이 다시 붙거나, 탭이 다시 보이거나, 종의 숫자가 바뀔 때도 받아 온다.
 */
import type { requestDrawer } from './drawer';
import type { Item } from './item';

interface AppSocket {
  connected?: boolean;
  on?: (name: string, listener: (note?: { notification_type?: string }) => void) => void;
  /** 옛 스크립트가 이미 듣고 있는지. 같은 소켓을 둘이 듣지 않도록 함께 쓰는 표시다. */
  __fomsDwrdBound?: boolean;
}

/** 다른 화면과 라이브러리가 전역에 둔 이름. 이 파일에서 쓰는 만큼만 적는다. */
const page = window as unknown as {
  /** 공용 머리가 만든 소켓. */
  __appSocket?: AppSocket;
  /** 공용 머리의 종. */
  FOMSNotificationBadge?: { subscribe?: (name: string, listener: (count: number) => void) => void };
};

/** 도면을 고쳐 달라는 요청 알림. */
const TYPES: Record<string, number> = { DRAWING_REVISION: 1, DRAWING_FACTORY_REQUEST: 1 };
/** 소켓으로 받아 온 바로 뒤에 종의 숫자가 바뀌는 것은 같은 일이다. 또 받아 오면 반짝임이 지워진다. */
const BADGE_SKIP_MS = 2000;

/** 이 탭이 마지막으로 본 가장 큰 알림 번호. 처음 받아 온 뒤에 정한다. */
let lastId: number | null = null;
let bound: AppSocket | null = null;
let badgeCount: number | null = null;
let tries = 0;
let socketAt = 0;

function api(): typeof window.FOMSRequestDrawer { return window.FOMSRequestDrawer; }

function hasRoot(): boolean { return !!document.querySelector('[data-dwrd-root]:not([hidden])'); }

function maxId(items: Item[]): number {
  return (items || []).reduce(function (m, it) { return Math.max(m, Number(it.id) || 0); }, 0);
}

/** 마지막으로 본 번호 뒤에 온 요청. 소켓 신호로 받아 왔는데 새것이 없으면 안 본 요청 하나를 짚는다. */
function freshOnes(drawer: typeof requestDrawer, items: Item[], after: number, reason: string): Item[] {
  const fresh = items.filter((item) => drawer.isFreshRequest(item, after));
  if (reason !== 'socket' || fresh.length) return fresh;
  return items.filter((item) => drawer.isFreshRequest(item, 0)).slice(0, 1);
}

function onLoaded(event: Event): void {
  const drawer = api();
  if (!drawer) return;
  const { items, reason } = (event as CustomEvent<{ items: Item[]; reason: string }>).detail;
  if (reason === 'socket') socketAt = Date.now();
  if (lastId === null) {
    lastId = maxId(items);
    if (reason !== 'socket') return; // 화면을 처음 열 때는 저절로 열지 않는다
  }
  const fresh = freshOnes(drawer, items, lastId, reason);
  lastId = Math.max(lastId, maxId(items));
  if (!fresh.length) return;
  fresh.sort((a, b) => (Number(b.id) || 0) - (Number(a.id) || 0));
  if (!drawer.isOpen()) drawer.open();
  drawer.flash(fresh[0]!.id);
}

function pull(reason: string): void {
  const A = api();
  if (A && hasRoot()) A.reload(reason);
}

function onNote(data?: { notification_type?: string }): void {
  const type = data && data.notification_type;
  if (!type || !TYPES[type] || !hasRoot()) return;
  socketAt = Date.now();
  pull('socket');
}

/** 소켓에 붙는다. 붙었거나 이미 붙어 있으면 true 다. */
function bind(): boolean {
  const s = page.__appSocket;
  if (!s || s === bound || typeof s.on !== 'function') return !!bound;
  bound = s;
  if (s.__fomsDwrdBound) return true;
  s.__fomsDwrdBound = true;
  s.on('erp_notification', onNote);
  // 처음 붙을 때는 화면을 열며 받아 온 것과 같으므로, 끊겼다 다시 붙을 때만 받아 온다.
  let seen = !!s.connected;
  s.on('connect', function () { if (seen) pull('socket-connect'); seen = true; });
  return true;
}

/** 공용 머리가 소켓을 늦게 만들 수 있어 잠깐 동안 다시 붙여 본다. */
function bindSoon(): void {
  if (bind() || tries >= 20) return;
  tries += 1;
  window.setTimeout(bindSoon, 1500);
}

function watchBadge(): void {
  const B = page.FOMSNotificationBadge;
  if (!B || typeof B.subscribe !== 'function') return;
  B.subscribe('drawing-request-drawer', function (count) {
    const prev = badgeCount;
    badgeCount = count;
    if (prev !== null && prev !== count && Date.now() - socketAt > BADGE_SKIP_MS) pull('badge');
  });
}

function start(): void { bindSoon(); watchBadge(); }

export function followRequests(): void {
  document.addEventListener('foms:dwrd-loaded', onLoaded); // perf-ok: main.ts 의 startOnce 가 탭마다 한 번만 부른다
  document.addEventListener('visibilitychange', () => { // perf-ok: main.ts 의 startOnce 가 탭마다 한 번만 부른다
    if (document.visibilityState !== 'visible') return;
    bind();
    pull('visible');
  });
  document.addEventListener('foms:erp-shell-fragment-swapped', () => { // perf-ok: main.ts 의 startOnce 가 탭마다 한 번만 부른다
    tries = 0;
    bindSoon();
  });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); // perf-ok: main.ts 의 startOnce 가 탭마다 한 번만 부른다
  else start();
}
