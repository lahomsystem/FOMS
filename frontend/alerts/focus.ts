/** 알림을 눌러 들어온 주소(?open_notif=번호)면 종 목록을 펼치고 그 줄을 짚어 준다. */

type Page = Window & {
  FOMSNotificationCenter?: { open?: () => void };
  bootstrap?: { Offcanvas?: unknown };
};

const PARAM = 'open_notif';
const FOCUS_CLASS = 'is-focus-target';
const SHEET_ID = 'erp-mobile-notification-sheet';
const OPEN_RETRY_MS = 200;
/** 5초쯤 기다려도 알림 창이나 부트스트랩이 없는 화면이면 그만둔다. */
const OPEN_RETRY_MAX = 25;
/** 목록을 못 불러와도 이만큼 지나면 주소를 정리한다. */
const LIST_WAIT_MS = 8000;
/** 짚은 뒤에도 이동안은 목록이 다시 그려지면 다시 짚는다. */
const REMARK_MS = 4000;
/** 창이 올라오는 동안 줄의 자리가 바뀌므로, 다 올라온 뒤에 한 번 더 맞춘다. */
const SCROLL_AGAIN_MS = 400;

let pendingId: string | null = null;
let marked = false;
let listTimer: number | null = null;

function readTargetId(): string | null {
  let raw = '';
  try {
    raw = new URLSearchParams(window.location.search || '').get(PARAM) || '';
  } catch {
    return null;
  }
  // 선택자에 그대로 넣으므로 숫자가 아니면 버린다.
  return /^[1-9][0-9]{0,9}$/.test(raw) ? raw : null;
}

/** 새로 고침해도 다시 열리지 않게 주소에서 알림 번호만 지운다. */
function cleanUrl(): void {
  try {
    const url = new URL(window.location.href, window.location.origin || undefined);
    if (!url.searchParams.has(PARAM)) return;
    url.searchParams.delete(PARAM);
    const next = url.pathname + (url.search || '') + (url.hash || '');
    window.history.replaceState(window.history.state, '', next);
  } catch {
    // 주소를 못 고쳐도 알림 창은 그대로 쓸 수 있다.
  }
}

function finish(): void {
  pendingId = null;
  if (listTimer) {
    window.clearTimeout(listTimer);
    listTimer = null;
  }
  cleanUrl();
}

function markRow(id: string): boolean {
  const row = document.querySelector(`[data-foms-notif-row][data-foms-notif-id="${id}"]`);
  if (!row) return false;
  row.classList.add(FOCUS_CLASS);
  const scroll = (): void => row.scrollIntoView({ block: 'center', behavior: 'smooth' });
  scroll();
  window.setTimeout(scroll, SCROLL_AGAIN_MS);
  return true;
}

/** 창을 열면 목록이 잇달아 두 번 그려지기도 해서, 처음 짚은 뒤에도 잠시는 그려질 때마다 다시 짚는다. */
export function onListRendered(): void {
  if (!pendingId) return;
  if (!markRow(pendingId)) {
    // 받은 목록에 그 줄이 없다. 다음에 그릴 때 나타나면 그때 짚는다.
    cleanUrl();
    return;
  }
  if (marked) return;
  marked = true;
  cleanUrl();
  if (listTimer) window.clearTimeout(listTimer);
  listTimer = window.setTimeout(finish, REMARK_MS);
}

function canOpen(page: Page): boolean {
  return typeof page.FOMSNotificationCenter?.open === 'function'
    && !!page.bootstrap?.Offcanvas
    && !!document.getElementById(SHEET_ID);
}

function openWhenReady(tries: number): void {
  if (!pendingId) return;
  const page = window as Page;
  if (canOpen(page)) {
    listTimer = window.setTimeout(finish, LIST_WAIT_MS);
    page.FOMSNotificationCenter?.open?.();
    return;
  }
  if (tries >= OPEN_RETRY_MAX) {
    finish();
    return;
  }
  window.setTimeout(() => openWhenReady(tries + 1), OPEN_RETRY_MS);
}

export function focusFromUrl(): void {
  const id = readTargetId();
  if (!id || pendingId) return;
  pendingId = id;
  marked = false;
  openWhenReady(0);
}
