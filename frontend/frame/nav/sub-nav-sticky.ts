/** ERP 탭 줄(.erp-pro-nav)이 전체 메뉴 바로 밑에 붙도록 메뉴 높이를 --foms-global-nav-sticky-h 로 알려 준다. */

import { pageZoom } from '../../shell/zoom';

function syncGlobalNavHeight(): void {
  const nav = document.querySelector('nav.layout-global-nav');
  let offset = 0;
  if (nav) {
    const navStyle = window.getComputedStyle(nav);
    if (navStyle.position === 'sticky' && navStyle.display !== 'none') {
      offset = nav.getBoundingClientRect().height || 0;
    }
  }
  // 잰 높이는 보이는 px 이고 CSS 변수는 배율을 곱하기 전 px 라 나눠 넣는다.
  document.documentElement.style.setProperty('--foms-global-nav-sticky-h', Math.round(offset / pageZoom()) + 'px');
}

function init(): void {
  syncGlobalNavHeight();
  window.addEventListener('resize', syncGlobalNavHeight, { passive: true });
  const nav = document.querySelector('nav.layout-global-nav');
  if (nav && window.ResizeObserver) {
    new ResizeObserver(syncGlobalNavHeight).observe(nav);
  }
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}
