/** 화면 크기 배율. 잰 자리(getBoundingClientRect · 손가락 자리)는 보이는 크기이고, CSS 에 적는 값은 배율 전 크기다. */

type WithZoom = Window & { fomsUiZoom?: () => number };

export function uiZoom(): number {
  return Number((window as WithZoom).fomsUiZoom?.()) || 1;
}
