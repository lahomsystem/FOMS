/** 위 메뉴를 누른 뒤 넘어가는 동안의 표시. */

let activeNavLink: Element | null = null;

function setNavLoadingStatus(message: string): void {
  const live = document.getElementById('layout-nav-loading-status');
  if (!live) {
    return;
  }
  live.textContent = '';
  window.setTimeout(function () {
    if (live.isConnected) {
      live.textContent = message || '';
    }
  }, 0);
}

function clearActiveNavLink(): void {
  if (!activeNavLink || !activeNavLink.classList) {
    activeNavLink = null;
    return;
  }
  activeNavLink.classList.remove('is-nav-loading-target');
  activeNavLink.removeAttribute('aria-disabled');
  activeNavLink = null;
}

export function beginNavLoading(a: Element | null): void {
  const nav = document.querySelector('nav.layout-global-nav');
  const main = document.getElementById('main-content');
  clearActiveNavLink();
  if (a && a.classList) {
    activeNavLink = a;
    activeNavLink.classList.add('is-nav-loading-target');
    activeNavLink.setAttribute('aria-disabled', 'true');
  }
  document.body.classList.add('is-nav-loading');
  if (nav) {
    nav.setAttribute('data-nav-loading', '1');
  }
  if (main) {
    main.setAttribute('aria-busy', 'true');
  }
  setNavLoadingStatus('페이지 이동 중...');
}

export function endNavLoading(): void {
  const nav = document.querySelector('nav.layout-global-nav');
  const main = document.getElementById('main-content');
  document.body.classList.remove('is-nav-loading');
  if (nav) {
    nav.removeAttribute('data-nav-loading');
  }
  if (main) {
    main.removeAttribute('aria-busy');
  }
  clearActiveNavLink();
  setNavLoadingStatus('');
}
