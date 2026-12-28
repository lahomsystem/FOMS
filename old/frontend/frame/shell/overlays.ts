/** 화면을 갈아 끼우기 전에 열린 창과 그 창이 걸어 둔 화면 잠금을 치운다. */
import { bootstrapParts, clearBodyOverlayState, disposeOverlaySafely } from './bootstrap-cleanup';

/** 우리 창은 열 때 html 이나 body 에 `…-open` · `…-lock` 을 달아 뒤 화면이 움직이지 않게 한다. */
const PAGE_LOCK_CLASS = /^[\w-]+-(open|lock)$/;

function isShown(element: HTMLElement): boolean {
  if (element.hidden) return false;
  const { display, visibility } = window.getComputedStyle(element);
  return display !== 'none' && visibility !== 'hidden' && element.getClientRects().length > 0;
}

function openOverlayOutside(container: Element): boolean {
  const windows = document.querySelectorAll<HTMLElement>('[role="dialog"], [aria-modal="true"], dialog[open]');
  return Array.from(windows).some((element) => !container.contains(element) && isShown(element));
}

/** 창이 사라지고 잠금만 남으면 어느 화면에서도 스크롤이 되지 않는다. */
function clearOrphanPageLocks(container: Element): void {
  // 본문 밖에 열린 창이 있으면 그 창이 건 잠금일 수 있어 그대로 둔다.
  if (openOverlayOutside(container)) return;
  for (const { classList } of [document.documentElement, document.body]) {
    Array.from(classList).filter((name) => PAGE_LOCK_CLASS.test(name)).forEach((name) => classList.remove(name));
  }
}

/** Bootstrap 은 뒤 배경과 화면 잠금을 본문 밖(body)에 두므로, 본문만 바꾸면 그것들이 남는다. */
export function teardownOpenOverlays(container: Element | null): void {
  const parts = bootstrapParts();
  if (!container || !parts) return;
  for (const [kind, part] of [['offcanvas', parts.Offcanvas], ['modal', parts.Modal]] as const) {
    if (!part) continue;
    container.querySelectorAll(`.${kind}.show`).forEach((element) => {
      const instance = part.getInstance(element);
      if (instance) disposeOverlaySafely(element, instance, kind);
    });
  }
  clearBodyOverlayState();
  clearOrphanPageLocks(container);
}
