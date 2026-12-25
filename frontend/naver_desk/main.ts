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

function listen(): void {
  document.addEventListener('click', onClick);
  document.addEventListener('change', onChange);
  document.addEventListener('keydown', onKeydown);
  document.addEventListener('input', onInput);
  document.addEventListener('show.bs.modal', onModalShow);
  window.addEventListener('popstate', onPopState);
  // scroll 과 <dialog> 의 close 는 위로 올라오지 않아 내려가는 길에서 받는다.
  document.addEventListener('scroll', onChipsScroll, true);
  window.addEventListener('scroll', onToTopScroll, { passive: true });
  document.addEventListener('shown.bs.collapse', syncMenuTop);
  document.addEventListener('close', onHistSheetClose, true);
  document.addEventListener('close', onSheetClose, true);
  document.addEventListener('hidden.bs.modal', onProxyModalHidden);
  watchPhoneWidth();
  window.addEventListener('resize', scheduleNavOffset);
  if (typeof window.ResizeObserver === 'function') window.addEventListener('DOMContentLoaded', observeNav);
}

startScreen('.naver-workbench', '', () => {
  listen();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
});
