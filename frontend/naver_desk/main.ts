/**
 * 네이버 작업대를 켠다.
 *
 * 옆 창은 통째로 갈아 끼워지므로 요소마다 붙이지 않고 문서 한 곳에서 받는다. 되돌릴 수 없는 일은 물음 창의 단추로만 보낸다.
 * 처음 그릴 때와 누를 때의 차례가 옛 화면과 같도록 붙이는 차례를 지킨다.
 */
import { startScreen } from '../shell/start';
import { onChipsScroll, onToTopScroll, syncMenuTop } from './chrome/chips';
import { observeNav, scheduleNavOffset } from './chrome/head_offset';
import { PHONE_QUERY } from './lib/dom';
import { onModalShow } from './lib/modals';
import { init, onChange, onClick, onInput, onKeydown } from './list/events';
import { onPopState } from './list/rows';
import { layerOpen, leaveLayer } from './phone/layer';
import { onProxyModalHidden } from './phone/primary';
import { onHistSheetClose, onSheetClose } from './phone/sheets';

/** 휴대폰 너비를 벗어나면 화면을 덮던 겹을 접는다. 남겨 두면 뒤의 목록을 누를 수 없다. */
function watchPhoneWidth(): void {
  if (typeof window.matchMedia !== 'function') return;
  const phone = window.matchMedia(PHONE_QUERY);
  const onLeave = (event: MediaQueryListEvent): void => {
    if (!event.matches && layerOpen()) leaveLayer();
  };
  if (typeof phone.addEventListener === 'function') phone.addEventListener('change', onLeave);
  else if (typeof phone.addListener === 'function') phone.addListener(onLeave); // 사파리 13 까지
}

/** 붙이는 차례대로 적는다. scroll 과 <dialog> 의 close 는 위로 올라오지 않아 내려가는 길에서 받는다. */
const LISTENERS: readonly [EventTarget, string, unknown, (boolean | AddEventListenerOptions)?][] = [
  [document, 'click', onClick],
  [document, 'change', onChange],
  [document, 'keydown', onKeydown],
  [document, 'input', onInput],
  [document, 'show.bs.modal', onModalShow],
  [window, 'popstate', onPopState],
  [document, 'scroll', onChipsScroll, true],
  [window, 'scroll', onToTopScroll, { passive: true }],
  [document, 'shown.bs.collapse', syncMenuTop],
  [document, 'close', onHistSheetClose, true],
  [document, 'close', onSheetClose, true],
  [document, 'hidden.bs.modal', onProxyModalHidden],
  [window, 'resize', scheduleNavOffset],
];

function listen(): void {
  for (const [target, name, act, how] of LISTENERS) {
    target.addEventListener(name, act as EventListener, how); // perf-ok: 이 주소는 셸이 갈아 끼우지 않고 통째로 읽어 문서마다 한 번만 돈다
  }
  watchPhoneWidth();
  if (typeof window.ResizeObserver === 'function') window.addEventListener('DOMContentLoaded', observeNav, { once: true });
}

startScreen('.naver-workbench', '', () => {
  listen();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init, { once: true });
  else init();
});
