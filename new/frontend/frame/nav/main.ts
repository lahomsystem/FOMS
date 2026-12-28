/** 위 메뉴의 누름과 미리 받기를 묶는다. 고장 나거나 못 받으면 화면을 통째로 연다. */
import { ask } from '../../shell/hub';
import { beginNavLoading, endNavLoading } from './loading';
import { isG1A, isSameOriginDocumentHref, normalizePath } from './paths';
import { navigateG1A, onPopState } from './swap';
import { prefetchOnce, scheduleWarm } from './warm';

function shouldHandleClick(a: HTMLAnchorElement, ev: MouseEvent): boolean {
  if (!a || a.getAttribute('data-gnav-ignore') === '1') {
    return false;
  }
  if (ev.defaultPrevented) {
    return false;
  }
  if (ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) {
    return false;
  }
  if (a.target === '_blank') {
    return false;
  }
  if (a.hasAttribute('download')) {
    return false;
  }
  const href = a.getAttribute('href');
  if (!href || href.charAt(0) === '#') {
    return false;
  }
  return true;
}

/** 일이 난 자리의 위 메뉴 링크. 위 메뉴의 링크가 아니면 null 이다. */
function navLink(ev: Event): HTMLAnchorElement | null {
  const nav = ev.currentTarget as Element | null;
  if (!nav || !nav.matches || !nav.matches('nav.layout-global-nav')) {
    return null;
  }
  const t = ev.target as Element | null;
  if (!t || !t.closest) {
    return null;
  }
  const a = t.closest<HTMLAnchorElement>('a[href]');
  if (!a || !nav.contains(a)) {
    return null;
  }
  return a;
}

function onNavClick(ev: Event): void {
  const a = navLink(ev);
  if (!a || !shouldHandleClick(a, ev as MouseEvent)) {
    return;
  }
  if (isSameOriginDocumentHref(a.href)) {
    beginNavLoading(a);
  }
  if (!isG1A(a.href)) {
    return;
  }
  ev.preventDefault();
  navigateG1A(a.href, a);
}

function warmTarget(ev: Event): void {
  const a = navLink(ev);
  if (!a) {
    return;
  }
  const path = normalizePath(a.getAttribute('href') || '');
  if (!path) {
    return;
  }
  prefetchOnce(path);
  if (isG1A(a.href)) {
    scheduleWarm(a.href);
  }
}

function boot(): void {
  const nav = document.querySelector('nav.layout-global-nav');
  if (!nav) {
    return;
  }
  endNavLoading();
  nav.addEventListener('click', onNavClick, true);
  nav.addEventListener('mouseover', warmTarget, true);
  nav.addEventListener('focusin', warmTarget, true);
  window.addEventListener('popstate', onPopState);
  window.addEventListener('pageshow', endNavLoading);
  window.addEventListener('load', endNavLoading);
}

/** 위 메뉴의 '내 할 일만 보기' 단추. 함수는 누를 때 찾는다. */
function bindMineOnly(): void {
  document.querySelectorAll('[data-foms-mine-only]').forEach(function (button) {
    button.addEventListener('click', function () {
      ask<() => void>('toggleGlobalMineOnly')?.();
    });
  });
}

function start(): void {
  bindMineOnly();
  boot();
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', start);
} else {
  start();
}
