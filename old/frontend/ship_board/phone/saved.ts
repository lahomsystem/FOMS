/** 출고 정보를 저장한 뒤 같은 화면을 다시 받아 줄의 시간과 시공자를 새 값으로 보인다. */
import { shell } from '../../shell/bridges/shell';
import type { Drawer } from './drawer';

const SAVED = 'foms:ship-phone-edit-saved';
/** 고치기 창이 닫혔다는 신호가 오지 않아도 이만큼 지나면 다시 받는다. */
const CLOSE_WAIT_MS = 800;

declare global {
  interface DocumentEventMap {
    'foms:ship-phone-edit-saved': CustomEvent;
  }
}

/** 저장이 끝났다고 알린다. 그사이 다른 화면으로 가서 듣는 곳이 없으면 지금 화면을 바로 다시 받는다. */
export function announceSaved(orderId: string, drawer: Drawer): void {
  const event = new CustomEvent(SAVED, { detail: { orderId }, cancelable: true });
  if (document.dispatchEvent(event)) reloadWhenClosed(drawer);
}

/** 고치기 창이 다 닫히고 가림막이 걷힌 뒤에 화면을 바꾼다. */
export function reloadWhenClosed(drawer: Drawer): void {
  const editor = document.getElementById('erp-shipment-mobile-edit-sheet');
  const isClosing = editor?.classList.contains('show') || editor?.classList.contains('hiding');
  if (!editor || !isClosing) {
    reloadScreen(drawer);
    return;
  }
  let isDone = false;
  const reloadOnce = (): void => {
    if (isDone) return;
    isDone = true;
    reloadScreen(drawer);
  };
  editor.addEventListener('hidden.bs.offcanvas', reloadOnce, { once: true });
  window.setTimeout(reloadOnce, CLOSE_WAIT_MS);
}

function reloadScreen(drawer: Drawer): void {
  const here = window.location.pathname + window.location.search;
  drawer.close();
  const erpShell = shell();
  if (typeof erpShell?.navigateByShell !== 'function') {
    window.location.reload();
    return;
  }
  erpShell.invalidateFragmentCache?.(here);
  Promise.resolve(erpShell.navigateByShell(here, { bypassCache: true, replaceHistory: true })).then(
    () => { if (typeof window.fomsShowToast === 'function') window.fomsShowToast('저장했어요'); },
    (error: unknown) => {
      console.error('저장한 뒤 화면을 다시 받지 못했습니다.', error);
      window.location.reload();
    },
  );
}
