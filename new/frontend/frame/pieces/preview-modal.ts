/** 미리 보기 창이 열리고 닫힐 때 할 일. 닫히면 확대를 풀고, 나머지는 창을 쓰는 화면이 정한다. */
import { resetZoom } from './preview-scale';

export interface ModalHooks {
  /** 켜면 창을 열기 전에 포커스가 있던 곳을 창에 적어 둔다. 되돌리는 일은 화면이 한다. */
  saveFocusOnShow?: boolean;
  onShow?: () => void;
  releaseFocusOnHide?: () => void;
  onHide?: () => void;
  restoreFocusOnHidden?: () => void;
  onHidden?: () => void;
}

type PreviewModal = HTMLElement & {
  _fomsPreviewModalZoomResetBound?: boolean;
  _fomsPreviewReturnFocus?: Element | null;
};

function keepFocus(modal: PreviewModal): void {
  const active = document.activeElement;
  if (active && active !== document.body && active !== document.documentElement) modal._fomsPreviewReturnFocus = active;
}

export function bindModalZoomReset(modal: PreviewModal | null, bodyId: string, given?: ModalHooks | null): void {
  if (!modal || modal._fomsPreviewModalZoomResetBound) return;
  modal._fomsPreviewModalZoomResetBound = true;
  const hooks = given ?? {};

  modal.addEventListener('show.bs.modal', () => {
    if (hooks.saveFocusOnShow) keepFocus(modal);
    hooks.onShow?.();
  });
  modal.addEventListener('hide.bs.modal', () => {
    hooks.releaseFocusOnHide?.();
    hooks.onHide?.();
  });
  modal.addEventListener('hidden.bs.modal', () => {
    resetZoom(document.getElementById(bodyId)?.querySelector('img') ?? null);
    hooks.restoreFocusOnHidden?.();
    hooks.onHidden?.();
  });
}
