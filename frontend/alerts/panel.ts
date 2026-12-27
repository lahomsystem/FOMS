/** 알림 창을 열고 닫고, 종마다 안 읽은 수를 보인다. */
import { loadList } from './panel_list';

/** 안 읽은 수는 화면 틀이 한 번만 물어 나눠 준다. 여기서 서버에 따로 묻지 않는다. */
interface Badge {
  getCount?: () => number;
  refresh?: (options: { force: boolean }) => unknown;
  subscribe?: (name: string, listener: (count: number) => void) => unknown;
}

interface Offcanvas {
  show(): void;
  hide(): void;
}

type Page = Window & {
  FOMSNotificationBadge?: Badge;
  bootstrap?: { Offcanvas?: { getOrCreateInstance(element: Element): Offcanvas } };
};

const SHEET_ID = 'erp-mobile-notification-sheet';

const badge = (): Badge | undefined => (window as Page).FOMSNotificationBadge;

/** 한 화면에 종이 여럿일 수 있어(위 줄, 태블릿 옆 줄) 모두 고친다. */
function renderBadge(count: number): void {
  const n = Number(count);
  const isShown = Number.isFinite(n) && n > 0;
  const text = n > 99 ? '99+' : String(n);
  document.querySelectorAll<HTMLElement>('[data-foms-notif-badge]').forEach((node) => {
    node.textContent = isShown ? text : '0';
    node.hidden = !isShown;
  });
}

function currentBadgeCount(): number {
  try {
    return badge()?.getCount?.() ?? 0;
  } catch {
    // 수를 못 읽어도 알림 창은 열려야 한다.
    return 0;
  }
}

/** 셸이 화면을 갈아 끼우면 종도 새로 그려지므로 수를 다시 적는다. */
export function repaintBadge(): void {
  renderBadge(currentBadgeCount());
}

export function subscribeBadge(): void {
  badge()?.subscribe?.('mobile-shell-notify-badge', renderBadge);
}

/** 알림을 고친 뒤 안 읽은 수를 바로 다시 묻게 한다. */
export function refreshBadge(): void {
  try {
    badge()?.refresh?.({ force: true });
  } catch {
    // 알림은 이미 고쳤으니 실패로 알리지 않는다. 수는 다음 차례에 맞춰진다.
  }
}

function getSheet(): HTMLElement | null {
  return document.getElementById(SHEET_ID);
}

function offcanvasOf(sheet: HTMLElement): Offcanvas | undefined {
  return (window as Page).bootstrap?.Offcanvas?.getOrCreateInstance(sheet);
}

function setExpanded(isOpen: boolean): void {
  document.querySelectorAll('[data-foms-notif-open]').forEach((btn) => btn.setAttribute('aria-expanded', String(isOpen)));
}

export function openSheet(): void {
  const sheet = getSheet();
  const offcanvas = sheet && offcanvasOf(sheet);
  if (!offcanvas) return;
  // 바깥을 누르거나 Esc 로 닫아도 종이 닫힘으로 바뀌게 한다.
  if (sheet.dataset.fomsNotifHideBound !== '1') {
    sheet.dataset.fomsNotifHideBound = '1';
    sheet.addEventListener('hidden.bs.offcanvas', () => setExpanded(false));
  }
  offcanvas.show();
  setExpanded(true);
  void loadList();
}

export function closeSheet(): void {
  const sheet = getSheet();
  if (sheet?.classList.contains('show')) offcanvasOf(sheet)?.hide();
  setExpanded(false);
}

export function toggleSheet(): void {
  const sheet = getSheet();
  if (!sheet) return;
  if (sheet.classList.contains('show')) closeSheet();
  else openSheet();
}

export function refreshIfOpen(): void {
  if (getSheet()?.classList.contains('show')) void loadList();
}
