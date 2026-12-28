/** ERP 화면의 '내 것만 보기'. 켜짐은 쿠키에 30일 남고, 셸이 옮겨 가는 주소에도 따라붙는다. */

import { shell } from '../../shell/bridges/shell';
import { ask, offer } from '../../shell/hub';
import { whenRead } from '../head/ready';
import { currentUrlFor, decorateUrl, isErpPath, isOrdersDashboard, ordersDashboardHasDrill, saysEveryone } from './mine-address';
import { announceMine, dropKeptScreens, installShellHooks, syncChrome } from './mine-screen';

const COOKIE_NAME = 'erp_mine_only';
const BOOTED = '__FOMS_ERP_MINE_ONLY_BOOTED';
const KEEP_SECONDS = 60 * 60 * 24 * 30;
const forOldScripts = { forOldScripts: true };

function getCookie(): string {
  const found = document.cookie.match(/\berp_mine_only=([^;]*)/);
  return found ? (found[1] || '').trim() : '';
}

function setCookie(on: boolean): void {
  const value = on ? '1' : '';
  const maxAge = on ? KEEP_SECONDS : 0;
  document.cookie = `${COOKIE_NAME}=${value}; path=/; max-age=${maxAge}; SameSite=Lax`;
}

function isActive(): boolean {
  return getCookie() === '1';
}

function decorateShellUrl(href: string): string {
  return decorateUrl(href, isActive);
}

/** 보고 있는 ERP 화면을 새 상태로 다시 받는다. */
function reloadScreen(on: boolean): void {
  if (!isErpPath(window.location.pathname || '')) return;
  const url = currentUrlFor(on);
  window.history.replaceState(window.history.state, '', url);
  dropKeptScreens();
  if (typeof shell()?.navigateByShell === 'function') {
    void shell()?.navigateByShell(url, { bypassCache: true });
    return;
  }
  window.location.href = url;
}

function toggle(): void {
  const on = !isActive();
  setCookie(on);
  syncChrome(on);
  announceMine(on);
  reloadScreen(on);
}

/** 화면을 새로 받지 않고, 지금 주소를 쿠키에 적힌 상태에 맞춘다. */
function matchUrlToCookie(): void {
  const path = window.location.pathname || '';
  if (!isErpPath(path)) {
    syncChrome(isActive());
    return;
  }
  const params = new URLSearchParams(window.location.search);
  const active = isActive();
  const towerScreen = isOrdersDashboard(path) && !ordersDashboardHasDrill(params);
  const hasMine = params.get('mine') === '1';
  const hasTower = params.get('tower_mine') === '1';
  const missing = active && (towerScreen ? !hasTower : !hasMine);
  if (missing || (!active && (hasMine || hasTower))) {
    window.history.replaceState(window.history.state, '', currentUrlFor(active));
  }
  syncChrome(active);
}

function linkOf(event: Event, selector: string): Element | null {
  const target = event.target as Element | null;
  return target?.closest ? target.closest(selector) : null;
}

/** 링크에 켜짐이나 꺼짐이 적혀 있으면 1, 0 으로 읽는다. 아무것도 없으면 null 이다. */
function wantedBy(href: string): boolean | null {
  let url: URL;
  try {
    url = new URL(href, window.location.origin);
  } catch {
    return null;
  }
  if (!isErpPath(url.pathname)) return null;
  if (url.searchParams.get('mine') === '1' || url.searchParams.get('tower_mine') === '1') return true;
  return saysEveryone(url.searchParams) ? false : null;
}

/** 내 것만 · 전체가 적힌 링크를 누르면 쿠키를 그 링크에 맞춘다. */
function followLink(event: Event): void {
  const link = linkOf(event, 'a[href]');
  if (!link || link.hasAttribute('data-foms-erp-no-shell') || link.hasAttribute('data-foms-mytasks-toggle')) return;
  const href = link.getAttribute('href');
  if (!href || href.charAt(0) === '#') return;
  const wanted = wantedBy(href);
  if (wanted === null || wanted === isActive()) return;
  setCookie(wanted);
  syncChrome(wanted);
  announceMine(wanted);
  dropKeptScreens();
}

function toggleFromTaskButton(event: Event): void {
  if (!linkOf(event, '[data-foms-mytasks-toggle]')) return;
  event.preventDefault();
  toggle();
}

function hookShell(): void {
  installShellHooks(decorateShellUrl);
}

function boot(): void {
  // 옛 스크립트가 이미 듣고 있으면 다시 달지 않는다.
  const booted = ask(BOOTED);
  if (!booted) offer(BOOTED, true, forOldScripts);
  matchUrlToCookie();
  hookShell();
  if (booted) return;
  document.addEventListener('click', followLink, true);
  document.addEventListener('click', toggleFromTaskButton, true);
  // 셸이 이 스크립트 뒤에 실리므로 한 번 더 건다.
  window.setTimeout(hookShell, 0);
}

offer('getErpMineOnlyCookie', getCookie, forOldScripts);
offer('setErpMineOnlyCookie', setCookie, forOldScripts);
offer('toggleGlobalMineOnly', toggle, forOldScripts);
offer('FOMS_ERP_MINE_ONLY', { COOKIE_NAME, getCookie, setCookie, isActive, decorateShellUrl, toggle, syncChrome }, forOldScripts);
whenRead(boot);
