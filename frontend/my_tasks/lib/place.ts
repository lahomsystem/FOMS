/** 지금 화면에 무엇을 띄울지 정한다. 셸이 화면 조각을 갈아 끼울 때마다 다시 본다. */

/** 휴대폰 단추 · PC 서랍 · 아무것도 띄우지 않음. */
export type Place = 'phone' | 'desk' | 'none';

/** 휴대폰 화면으로 보이는 조건. 세워 든 큰 태블릿도 들어간다(foms-shell.css 와 같다). */
const PHONE_SCREEN = '(max-width: 991.98px), ((min-width: 992px) and (pointer: coarse) and (orientation: portrait))';
/** 서랍을 두는 화면: 업무 화면 · 주문 수정 · 공지. */
const DESK_PAGES = /^\/(?:erp|edit|notices)(?:\/|$)/;
/** 그 가운데 서랍이 그림이나 표를 가리면 안 되는 화면: 도면 그리기 · 인쇄 · 라벨. */
const NOT_ON_DESK = /\/(?:wizard|print|label)$/;
/** 휴대폰에서 단추를 두지 않는 화면: 머리 줄에 뒤로 가기가 있거나 아래에 단추 줄이 있다. */
const PHONE_BUSY = '[data-foms-shell-back], .foms-drawing-action-bar, .foms-sticky-action-bar, .foms-wizard__action-bar';
const SWAPPED = ['foms:erp-shell-fragment-swapped', 'foms:main-content-swapped'];

/** 셸이 화면 조각을 갈아 끼울 때마다 부른다. */
export function onSwap(listener: () => void): void {
  SWAPPED.forEach((name) => document.addEventListener(name, listener));
}

export function placeNow(): Place {
  const path = window.location.pathname;
  if (window.self !== window.top) return 'none';
  if (!window.matchMedia(PHONE_SCREEN).matches) {
    return DESK_PAGES.test(path) && !NOT_ON_DESK.test(path) ? 'desk' : 'none';
  }
  const inPhoneShell = document.body.classList.contains('erp-mobile-v2-layout') && path.startsWith('/erp');
  return inPhoneShell && !document.querySelector(PHONE_BUSY) ? 'phone' : 'none';
}

/** 자리가 정해지거나 바뀔 때마다 부른다. 처음 한 번은 바로 부른다. */
export function watchPlace(listener: (place: Place) => void): void {
  let shown = placeNow();
  listener(shown);
  const look = () => {
    const now = placeNow();
    if (now === shown) return;
    shown = now;
    listener(now);
  };
  onSwap(look);
  window.matchMedia(PHONE_SCREEN).addEventListener('change', look);
}
