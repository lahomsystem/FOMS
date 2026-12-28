/** 휴대폰 셸: 아래 탭 높이를 CSS 에 알리고, 메뉴 서랍의 링크를 누르면 서랍을 닫는다. */
import { ask, offer } from '../../shell/hub';

const NAV_HEIGHT_VAR = '--erp-mobile-shell-nav-height';
const BOUND = '__ERP_MOBILE_SHELL_BOUND';

interface Offcanvas { hide(): void }
interface Bootstrap { Offcanvas?: { getOrCreateInstance(element: Element): Offcanvas } }

const wide = window.matchMedia('(min-width: 992px)');
const coarse = window.matchMedia('(pointer: coarse)');

let observedNav: HTMLElement | null = null;

/** 값이 같으면 쓰지 않는다. 쓸 때마다 브라우저가 문서 전체의 모양을 다시 계산한다. */
function writeNavHeight(value: string): void {
  const { style } = document.documentElement;
  if (style.getPropertyValue(NAV_HEIGHT_VAR) !== value) style.setProperty(NAV_HEIGHT_VAR, value);
}

/** 넓은 창에서 마우스를 쓰는 PC 에는 아래 탭이 보이지 않는다. */
const navIsHidden = (): boolean => wide.matches && !coarse.matches;

function onNavResize(entries: ResizeObserverEntry[]): void {
  const entry = entries[entries.length - 1];
  if (!entry || entry.target !== observedNav) return;
  if (navIsHidden()) {
    writeNavHeight('0px');
    return;
  }
  // borderBoxSize 는 사파리 15.4 부터 있다.
  const height = entry.borderBoxSize?.[0]?.blockSize ?? observedNav.offsetHeight;
  writeNavHeight(`${Math.round(height)}px`);
}

/** 화면을 갈아 끼우면 아래 탭도 새 요소가 된다. 높이를 바로 재면 화면이 느려지므로 브라우저가 알려 줄 때까지 기다린다. */
function observeNav(observer: ResizeObserver): void {
  const nav = document.querySelector<HTMLElement>('.erp-mobile-bottom-nav');
  if (nav === observedNav) return;
  if (observedNav) observer.unobserve(observedNav);
  observedNav = nav;
  if (nav) observer.observe(nav);
}

function closeDrawerOnLink(): void {
  const drawer = document.getElementById('erp-mobile-menu-drawer');
  const maker = ask<Bootstrap>('bootstrap')?.Offcanvas;
  if (!drawer || !maker || drawer.dataset.fomsDrawerLinksBound === '1') return;
  drawer.dataset.fomsDrawerLinksBound = '1';
  const offcanvas = maker.getOrCreateInstance(drawer);
  drawer.querySelectorAll('a[href]').forEach((link) => link.addEventListener('click', () => offcanvas.hide()));
}

function goBack(button: HTMLElement): void {
  if (window.history.length > 1) {
    window.history.back();
    return;
  }
  const fallback = (button.getAttribute('data-foms-shell-back-href') || '').trim();
  window.location.href = fallback || document.referrer || '/erp/dashboard';
}

/** 뒤로 단추는 화면 안의 첫 누름 스크립트가 맡는다. 그것이 없는 화면에서만 여기서 묶는다. */
function bindBackButtons(): void {
  if (ask('__FOMS_EARLY_TAP_BOUND')) return;
  document.querySelectorAll<HTMLElement>('[data-foms-shell-back]').forEach((button) => {
    if (button.dataset.fomsShellBackBound === '1') return;
    button.dataset.fomsShellBackBound = '1';
    button.addEventListener('click', () => goBack(button));
  });
}

function bindPhoneShell(): void {
  const observer = new ResizeObserver(onNavResize);
  const init = (): void => {
    observeNav(observer);
    closeDrawerOnLink();
    bindBackButtons();
  };
  document.addEventListener('DOMContentLoaded', init);
  document.addEventListener('foms:main-content-swapped', init);
}

if (!ask(BOUND)) {
  offer(BOUND, true, { forOldScripts: true });
  bindPhoneShell();
}
