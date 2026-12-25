/** 세부 창이 열린 동안의 키. Esc 는 닫고, Tab 은 창 안을 돈다. */
import type { Drawer } from './drawer';
import { drawerOf, isCovered, isOpen, shownPhone } from './drawer';

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function pressKey(event: KeyboardEvent, drawer: Drawer): void {
  const phone = shownPhone();
  if (!isOpen(phone) || isCovered()) return;
  if (event.key === 'Escape') {
    event.preventDefault();
    drawer.close(phone);
  } else if (event.key === 'Tab') {
    keepTabInside(event, drawerOf(phone));
  }
}

function keepTabInside(event: KeyboardEvent, panel: HTMLElement | null): void {
  const stops = [...(panel?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? [])]
    .filter((element) => !element.hidden && element.getClientRects().length > 0);
  const next = nextStop(stops, Boolean(panel?.contains(document.activeElement)), event.shiftKey);
  if (!next) return;
  event.preventDefault();
  next.focus();
}

/** 창 밖이나 창 끝에 있을 때 갈 곳. 창 가운데에 있으면 브라우저에 맡긴다. */
function nextStop(stops: HTMLElement[], isInside: boolean, isBack: boolean): HTMLElement | undefined {
  const [first] = stops;
  const last = stops[stops.length - 1];
  if (!isInside) return first;
  if (isBack) return document.activeElement === first ? last : undefined;
  return document.activeElement === last ? first : undefined;
}
