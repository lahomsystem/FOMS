/** 없어질 화면 요소에 Bootstrap 이 붙여 둔 것을 치운다. */

type OverlayKind = 'offcanvas' | 'modal';

interface Instance {
  dispose(): void;
}

interface Overlay extends Instance {
  hide(): void;
  _isTransitioning?: boolean;
}

interface Part<T> {
  getInstance(element: Element): T | null;
}

type PlainName = 'Collapse' | 'Toast' | 'Dropdown' | 'Tooltip' | 'Popover';
type Parts = Partial<Record<'Modal' | 'Offcanvas', Part<Overlay>> & Record<PlainName, Part<Instance>>>;

/** 여닫는 움직임(0.3초)이 끝났다는 소식이 오지 않아도 이만큼 뒤에는 치운다. */
const OVERLAY_DISPOSE_FALLBACK_MS = 1000;

const DISPOSE_SELECTOR =
  '.modal, .offcanvas, .collapse, .collapsing, .toast, [data-bs-toggle="dropdown"], [data-bs-original-title]';
const PLAIN_NAMES: readonly PlainName[] = ['Collapse', 'Toast', 'Dropdown', 'Tooltip', 'Popover'];

/** 여닫는 움직임이 끝나면 치우기로 한 창. */
const waiting = new WeakSet<Element>();

export function bootstrapParts(): Parts | undefined {
  return (window as unknown as { bootstrap?: Parts }).bootstrap;
}

export function clearBodyOverlayState(): void {
  document.querySelectorAll('.offcanvas-backdrop, .modal-backdrop').forEach((backdrop) => backdrop.remove());
  document.body.classList.remove('modal-open');
  document.body.style.removeProperty('overflow');
  document.body.style.removeProperty('padding-right');
}

function overlayTransitioning({ classList }: Element, overlay: Overlay): boolean {
  return classList.contains('showing') || classList.contains('hiding') || overlay._isTransitioning === true;
}

function disposeAfterTransition(element: Element, overlay: Overlay, kind: OverlayKind): void {
  waiting.add(element);
  let done = false;
  const finish = (cutShort: boolean): void => {
    if (done) return;
    done = true;
    element.removeEventListener(`hidden.bs.${kind}`, onHidden);
    element.removeEventListener(`shown.bs.${kind}`, onShown);
    try {
      overlay.dispose();
    } catch (error) {
      console.warn('[erp-shell] 겹층 늦은 dispose 실패:', kind, error);
    }
    if (cutShort && !document.querySelector('.offcanvas.show, .modal.show')) clearBodyOverlayState();
  };
  const onHidden = (): void => finish(false);
  const onShown = (): void => {
    element.removeEventListener(`shown.bs.${kind}`, onShown);
    try {
      overlay.hide();
    } catch {
      finish(true); // 닫지 못하면 닫혔다는 소식도 오지 않는다.
    }
  };
  element.addEventListener(`hidden.bs.${kind}`, onHidden);
  if (element.classList.contains('showing')) element.addEventListener(`shown.bs.${kind}`, onShown);
  window.setTimeout(() => finish(true), OVERLAY_DISPOSE_FALLBACK_MS);
}

/** 여닫는 중에 바로 치우면 Bootstrap 이 나중에 없어진 요소를 만지다 오류를 낸다. 그래서 다 닫힌 뒤에 치운다. */
export function disposeOverlaySafely(element: Element, overlay: Overlay, kind: OverlayKind): void {
  if (waiting.has(element)) return;
  if (overlayTransitioning(element, overlay)) {
    disposeAfterTransition(element, overlay, kind);
    return;
  }
  try {
    overlay.dispose();
  } catch (error) {
    console.warn('[erp-shell] 겹층 dispose 실패:', kind, error);
  }
}

function disposeOverlayOn(element: Element, part: Part<Overlay> | undefined, kind: OverlayKind): void {
  const overlay = part?.getInstance?.(element);
  if (overlay) disposeOverlaySafely(element, overlay, kind);
}

function disposePlain(element: Element, part: Part<Instance> | undefined): void {
  try {
    part?.getInstance?.(element)?.dispose();
  } catch {
    // 곧 없어질 요소라 치우지 못해도 화면은 그대로 바꾼다.
  }
}

/** 닫혀 있는 것까지 모두 치운다. Bootstrap 이 요소를 붙들고 있어, 두면 옛 화면이 통째로 메모리에 남는다. */
export function disposeBootstrapInstances(container: Element | null): void {
  const parts = bootstrapParts();
  if (!container || !parts) return;
  container.querySelectorAll(DISPOSE_SELECTOR).forEach((element) => {
    if (waiting.has(element)) return;
    disposeOverlayOn(element, parts.Modal, 'modal');
    disposeOverlayOn(element, parts.Offcanvas, 'offcanvas');
    PLAIN_NAMES.forEach((name) => disposePlain(element, parts[name]));
  });
}
