/** 내 것만 보기의 단추 모양을 맞추고, ERP 셸에 알린다. */

import { shell, type ErpShell } from '../../shell/bridges/shell';
import { currentUrlFor, isOrdersDashboard } from './mine-address';

function updateTopButton(on: boolean): void {
  const button = document.getElementById('global-mine-only-btn');
  const icon = document.getElementById('global-mine-only-icon');
  button?.setAttribute('aria-pressed', on ? 'true' : 'false');
  if (icon) icon.style.color = on ? '#0d6efd' : '#6c757d';
}

/** 휴대폰의 '내 할 일' 단추. 주문 현황에서만 누르면 갈 주소를 고쳐 둔다. */
function updateTaskButtons(on: boolean): void {
  document.querySelectorAll('[data-foms-mytasks-toggle]').forEach((button) => {
    button.classList.toggle('is-active', on);
    button.setAttribute('aria-pressed', on ? 'true' : 'false');
    if (isOrdersDashboard(window.location.pathname || '')) button.setAttribute('href', currentUrlFor(!on));
  });
}

export function syncChrome(on: boolean): void {
  updateTopButton(on);
  updateTaskButtons(on);
}

export function announceMine(on: boolean): void {
  document.dispatchEvent(new CustomEvent('foms:erp-mine-only-changed', { detail: { active: !!on } }));
}

/** 받아 둔 ERP 화면은 앞 상태로 그려졌으니 버린다. */
export function dropKeptScreens(): void {
  if (typeof shell()?.invalidatePrimaryNavFragmentCache === 'function') shell()?.invalidatePrimaryNavFragmentCache();
  if (typeof shell()?.invalidateFragmentCache === 'function') shell()?.invalidateFragmentCache(true);
}

type HookedShell = ErpShell & { _mineHookInstalled?: boolean };

/** 셸이 옮겨 가거나 미리 받는 주소에도 내 것만 보기가 붙게 한다. 셸마다 한 번만 건다. */
export function installShellHooks(decorate: (url: string) => string): void {
  const erp = shell() as HookedShell | null;
  if (!erp || erp._mineHookInstalled) return;
  const navigate = erp.navigateByShell;
  if (typeof navigate === 'function') {
    erp.navigateByShell = function (this: ErpShell, url, options) {
      return navigate.call(this, decorate(url), options);
    };
  }
  const prefetch = erp.prefetchShellFragment;
  if (typeof prefetch === 'function') {
    erp.prefetchShellFragment = function (this: ErpShell, url) {
      return prefetch.call(this, decorate(url));
    };
  }
  erp._mineHookInstalled = true;
}
