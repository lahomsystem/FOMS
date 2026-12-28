/** 화면 자판이 가린 높이를 CSS 변수로 알려, 아래에 붙은 단추 줄이 자판 위로 올라오게 한다. */
import { page } from './page';

export function startKeyboardInset(): void {
  const seen = window.visualViewport;
  if (!seen) return;
  const sync = (): void => {
    const covered = Math.max(0, Math.round(window.innerHeight - seen.height - seen.offsetTop));
    // 잰 높이는 화면 크기 배율이 곱해진 값이고 CSS 변수는 곱하기 전 값이다.
    const zoom = page.fomsUiZoom ? page.fomsUiZoom() : 1;
    document.documentElement.style.setProperty('--foms-keyboard-h', `${Math.round(covered / zoom)}px`);
  };
  seen.addEventListener('resize', sync);
  seen.addEventListener('scroll', sync);
  window.addEventListener('resize', sync);
  sync();
}
