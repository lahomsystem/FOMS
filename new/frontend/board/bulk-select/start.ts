/** 태블릿에서 주문 여럿 고르기를 현황판에 건다. */
import { oldScriptRan } from '../../shell/hub';
import { stopWhenRemoved, type Stop } from '../../shell/screen';
import { onCheckChange, removeBar } from './selection';
import { wideTouchScreen } from './tablet';
import { clearPress, onClick, onMove, onPress, onScreenChange, onSwapped } from './touch';

/** 같은 일을 하는 옛 스크립트(tablet-bulk-select.js)가 도는 탭에 남기는 이름. 둘이 함께 들으면 한 번 누를 때 골랐다가 도로 빠진다. */
const OLD_SCRIPT = '__FOMS_TABLET_BULK_SELECT_BOUND';

export function bindBulkSelect(root: HTMLElement): void {
  const stops: Stop[] = [];

  function listen<E extends Event>(target: EventTarget, type: string, handler: (event: E) => void, capture = false): void {
    // 옛 스크립트는 이 파일보다 늦게 실릴 수 있어 일이 생길 때마다 본다.
    const unlessOld = (event: Event): void => { if (!oldScriptRan(OLD_SCRIPT)) handler(event as E); };
    target.addEventListener(type, unlessOld, capture);
    stops.push(() => target.removeEventListener(type, unlessOld, capture));
  }

  listen(document, 'pointerdown', onPress, true);
  listen(document, 'pointermove', onMove, true);
  listen(document, 'pointerup', clearPress, true);
  listen(document, 'pointercancel', clearPress, true);
  listen(document, 'click', onClick, true);
  listen(document, 'change', onCheckChange);
  listen(wideTouchScreen, 'change', onScreenChange);
  listen(document, 'foms:erp-shell-fragment-swapped', onSwapped);
  listen(document, 'foms:main-content-swapped', onSwapped);
  stopWhenRemoved(root, [...stops, removeBar]);
}
