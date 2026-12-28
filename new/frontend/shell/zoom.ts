/**
 * 직원이 정한 화면 크기 배율. 정하지 않았으면 1 이다.
 * 잰 자리(getBoundingClientRect · 마우스 · 손가락)는 보이는 크기이고 CSS 에 적는 값은 배율을 곱하기 전 크기라, 나눠서 맞춘다.
 */
export function pageZoom(): number {
  const zoom = parseFloat(document.documentElement.getAttribute('data-foms-ui-zoom') || '');
  return zoom > 0 ? zoom : 1;
}
