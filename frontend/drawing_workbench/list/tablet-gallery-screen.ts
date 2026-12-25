/** 태블릿 작업실이 켜지는 화면인지 가리고, 누른 자리에서 가까운 요소를 찾는다. */

const LANDSCAPE_TOUCH = window.matchMedia('(min-width: 992px) and (orientation: landscape) and (pointer: coarse)');

let isUiReady = false;

/** 태블릿 모양 파일이 실렸는지 본다. 한 번 실린 모양은 빠지지 않으므로 다시 재지 않는다. */
function tabletUiReady(): boolean {
  if (!isUiReady) isUiReady = window.getComputedStyle(document.body).getPropertyValue('--foms-tablet-ui').trim() === 'ready';
  return isUiReady;
}

/** 가로로 든 태블릿인지. 아니면 카드를 길게 눌러도 고르지 않는다. */
export function isTabletLandscape(): boolean {
  return LANDSCAPE_TOUCH.matches && tabletUiReady();
}

/** 태블릿을 돌리거나 마우스를 꽂으면 부른다. */
export function onScreenChange(listener: () => void): void {
  if (LANDSCAPE_TOUCH.addEventListener) LANDSCAPE_TOUCH.addEventListener('change', listener);
  else LANDSCAPE_TOUCH.addListener(listener); // 사파리 13 이하에는 이것만 있다
}

export function gallery(): HTMLElement | null {
  return document.querySelector<HTMLElement>('.foms-drawing-gallery');
}

/** 일이 난 자리를 감싼 요소. 문서 자체에서 난 일이면 없다. */
export function closestOf<T extends Element = HTMLElement>(e: Event, selector: string): T | null {
  return e.target instanceof Element ? e.target.closest<T>(selector) : null;
}
