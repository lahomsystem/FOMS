/** 서비스 워커를 등록하고, 폰 화면에서는 홈 화면에 추가하라는 안내 줄을 띄운다. */

import { html, setHtml } from '../../shell/html';
import { ask } from '../../shell/hub';

interface InstallPrompt extends Event {
  prompt: () => unknown;
  userChoice: Promise<unknown>;
}
type Page = Window & { __FOMS_A2HS_BOUND?: boolean };

const page = window as unknown as Page;

let deferredPrompt: InstallPrompt | null = null;

// 서비스 워커는 PC 를 포함한 모든 화면에서 등록한다. 직접 등록하지 않고 frame-sync 가 내놓은 함수를 불러
// 두 번 등록하지 않게 한다. frame-sync 가 이 묶음보다 먼저 실려야 한다.
function registerPwaServiceWorker(): void {
  const register = ask<() => void>('fomsRegisterServiceWorker');
  if (typeof register === 'function') {
    register();
  }
}

function dismissed(): boolean {
  try {
    return localStorage.getItem('foms.a2hs.dismissed') === '1';
  } catch (e) {
    return false; // 저장소를 못 쓰면 닫은 적이 없는 것으로 본다
  }
}

function buildBar(): HTMLDivElement {
  const bar = document.createElement('div');
  bar.className = 'foms-a2hs-bar';
  setHtml(bar, html`
    <span>FOMS를 홈 화면에 추가하세요</span>
    <button type="button" class="foms-btn foms-btn--primary foms-btn--sm" data-a2hs-install>설치</button>
    <button type="button" class="foms-btn foms-btn--ghost foms-btn--sm" data-a2hs-dismiss>나중에</button>`);
  return bar;
}

function install(bar: HTMLElement): void {
  deferredPrompt!.prompt();
  deferredPrompt!.userChoice.finally(function () {
    bar.remove();
    deferredPrompt = null;
  });
}

function dismiss(bar: HTMLElement): void {
  try {
    localStorage.setItem('foms.a2hs.dismissed', '1');
  } catch (e) {
    /* 저장소를 못 쓰면 이번 줄만 닫는다 */
  }
  bar.remove();
}

function maybePrompt(): void {
  if (!deferredPrompt) return;
  // 안내 줄은 폰 화면에서만 띄운다. 이 스크립트는 PC 에도 실려서 여기서 가려야 한다.
  if (!document.querySelector('[data-erp-mobile-shell]')) return;
  if (window.matchMedia('(display-mode: standalone)').matches) return;
  if (dismissed()) return;
  const bar = buildBar();
  document.body.appendChild(bar);
  bar.querySelector('[data-a2hs-install]')!.addEventListener('click', () => install(bar));
  bar.querySelector('[data-a2hs-dismiss]')!.addEventListener('click', () => dismiss(bar));
}

function watchInstall(): void {
  window.addEventListener('beforeinstallprompt', function (ev) {
    ev.preventDefault();
    deferredPrompt = ev as InstallPrompt;
    maybePrompt();
  });
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', registerPwaServiceWorker);
  } else {
    registerPwaServiceWorker();
  }
}

if (!page.__FOMS_A2HS_BOUND) {
  page.__FOMS_A2HS_BOUND = true;
  watchInstall();
}
