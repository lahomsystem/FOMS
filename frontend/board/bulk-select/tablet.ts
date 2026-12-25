/** 태블릿을 가로로 놓고 손가락으로 쓰는 화면인지 본다. */

export const wideTouchScreen = window.matchMedia('(min-width: 992px) and (orientation: landscape) and (pointer: coarse)');
let stylesReady = false;

/** 태블릿 스타일이 실리면 `--foms-tablet-ui` 값이 생긴다. 한 번 실린 스타일은 사라지지 않으므로 그 뒤로는 다시 재지 않는다. */
function areStylesReady(): boolean {
  stylesReady ||= window.getComputedStyle(document.body).getPropertyValue('--foms-tablet-ui').trim() === 'ready';
  return stylesReady;
}

export function isTabletScreen(): boolean {
  return wideTouchScreen.matches && areStylesReady();
}
