/** 폰 아래 탭 줄의 강조 · 화면 제목 · 누름 반응. */

import { offer } from '../../shell/hub';

interface NavRow { id: string; prefix: string }
type Page = Window & { __FOMS_BOTTOM_NAV_SHELL_BOUND?: boolean };

const page = window as unknown as Page;

const NAV_PATH_MAP: NavRow[] = [
  { id: 'dashboard', prefix: '/erp/dashboard' },
  { id: 'measurement', prefix: '/erp/measurement' },
  { id: 'drawing_workbench', prefix: '/erp/drawing-workbench' },
  { id: 'production', prefix: '/erp/production' },
  { id: 'shipment', prefix: '/erp/shipment' },
  { id: 'as', prefix: '/erp/as' },
  { id: 'construction', prefix: '/erp/construction' },
  { id: 'completion', prefix: '/erp/completion' },
  { id: 'history', prefix: '/erp/history' },
  // 프리랜서 아래 탭 '내 수수료'. 빠지면 화면을 읽은 뒤 강조가 지워진다.
  { id: 'my_commission', prefix: '/erp/my-commission' },
];

const NAV_LABELS: Record<string, string> = {
  dashboard: '대시보드',
  measurement: '실측',
  drawing_workbench: '도면',
  production: '생산',
  shipment: '출고',
  as: 'AS',
  construction: '시공',
  completion: '완료',
  history: '이력',
  my_commission: '내 수수료',
};

function pathToNavId(pathname: string): string | null {
  let best = null as NavRow | null;
  NAV_PATH_MAP.forEach(function (row) {
    if (pathname === row.prefix || pathname.indexOf(row.prefix + '/') === 0) {
      if (!best || row.prefix.length > best.prefix.length) {
        best = row;
      }
    }
  });
  return best ? best.id : null;
}

function prefersReducedMotion(): boolean {
  try {
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  } catch (e) {
    return false;
  }
}

function playTapAck(el: HTMLElement): void {
  if (!el || prefersReducedMotion()) return;
  el.classList.remove('is-tap-ack');
  void el.offsetWidth; // 움직임을 처음부터 다시 틀려면 크기를 한 번 읽어야 한다
  el.classList.add('is-tap-ack');
  function onEnd() {
    el.classList.remove('is-tap-ack');
    el.removeEventListener('animationend', onEnd);
  }
  el.addEventListener('animationend', onEnd);
  window.setTimeout(function () {
    el.classList.remove('is-tap-ack');
  }, 320);
}

function initBottomNavTapFeedback(): void {
  const nav = document.querySelector<HTMLElement>('.erp-mobile-bottom-nav');
  if (!nav || nav.getAttribute('data-tap-feedback') === '1') return;
  nav.setAttribute('data-tap-feedback', '1');
  nav.addEventListener(
    'pointerdown',
    function (ev) {
      if (ev.button !== 0) return;
      const item = (ev.target as Element).closest<HTMLElement>('.erp-mobile-bottom-nav__item');
      if (!item) return;
      playTapAck(item);
    },
    { passive: true }
  );
}

function markActive(nav: Element, activeId: string | null): void {
  nav.querySelectorAll('.erp-mobile-bottom-nav__item').forEach(function (el) {
    el.classList.remove('is-active');
    el.setAttribute('aria-current', 'false');
  });
  if (!activeId) return;
  const link = nav.querySelector('[data-foms-nav-id="' + activeId + '"]');
  if (link) {
    link.classList.add('is-active');
    link.setAttribute('aria-current', 'page');
  }
}

function syncMobileChrome(activeId: string | null, pathname?: string): void {
  const nav = document.querySelector('.erp-mobile-bottom-nav');
  if (nav) markActive(nav, activeId);
  const title = document.querySelector('.erp-mobile-shell-header__title');
  if (title && activeId && NAV_LABELS[activeId]) {
    title.textContent = NAV_LABELS[activeId]!;
  }
  if (pathname) {
    document.documentElement.setAttribute('data-foms-active-nav', activeId || '');
  }
}

function syncFromLocation(): void {
  syncMobileChrome(pathToNavId(window.location.pathname), window.location.pathname);
}

function onFragmentSwapped(ev: Event): void {
  const shell = document.querySelector('[data-erp-mobile-shell]');
  if (!shell) return;
  // 아래 탭 줄은 셸 조각 안에 있어 화면이 바뀔 때마다 새로 들어온다. 누름 반응도 새 줄에 다시 단다.
  initBottomNavTapFeedback();
  const detail = ev && (ev as CustomEvent<{ url?: string } | null>).detail;
  const url = (detail && detail.url) || window.location.href;
  let pathname = '';
  try {
    pathname = new URL(url, window.location.origin).pathname;
  } catch (e) {
    pathname = window.location.pathname;
  }
  syncMobileChrome(pathToNavId(pathname), pathname);
}

offer('fomsSyncMobileBottomNav', syncMobileChrome, { forOldScripts: true });

if (!page.__FOMS_BOTTOM_NAV_SHELL_BOUND) {
  page.__FOMS_BOTTOM_NAV_SHELL_BOUND = true;
  document.addEventListener('foms:erp-shell-fragment-swapped', onFragmentSwapped);
  document.addEventListener('DOMContentLoaded', function () {
    initBottomNavTapFeedback();
    syncFromLocation();
  });
  window.addEventListener('popstate', syncFromLocation);
}
